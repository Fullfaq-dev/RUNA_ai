from __future__ import annotations

import asyncio
import os
import time
import logging
from typing import Dict, List, Optional, Any
from uuid import UUID
from contextlib import asynccontextmanager

from apps.api.src.config.models import Mem0Config

# Conditional import of mem0 with graceful degradation
try:
    from mem0 import Memory, AsyncMemory
    MEM0_AVAILABLE = True
except ImportError:
    Memory = None
    AsyncMemory = None
    MEM0_AVAILABLE = False

logger = logging.getLogger(__name__)

# Timeout constants for preventing blocking operations
MEMORY_INIT_TIMEOUT = 30.0  # 30 seconds for memory initialization
MEMORY_OP_TIMEOUT = 15.0    # 15 seconds for memory operations
CHROMA_OP_TIMEOUT = 10.0    # 10 seconds for ChromaDB operations


class MemoryService:
    """Service for managing user memory using Mem0."""

    def __init__(self, config: Mem0Config):
        self.config = config
        self._memory_instances: Dict[str, Any] = {}
        self._initialization_locks: Dict[str, asyncio.Lock] = {}
        self.available = MEM0_AVAILABLE
        logger.info(f"MemoryService initialized, mem0 available: {self.available}")

    def _create_directory_structure(self, path: str) -> None:
        """Create directory structure for ChromaDB safely."""
        try:
            import os
            os.makedirs(path, exist_ok=True)
            logger.debug(f"Created directory structure at {path}")
        except Exception as e:
            logger.error(f"Failed to create directory {path}: {e}")
            raise

    @asynccontextmanager
    async def _memory_context(self, user_id: str):
        """Async context manager for memory operations with cleanup."""
        memory = None
        try:
            memory = await self._get_memory_instance(user_id)
            if memory is None:
                raise RuntimeError("Failed to initialize memory instance")
            yield memory
        except Exception as e:
            logger.error(f"Error in memory context for user {user_id}: {e}")
            raise
        finally:
            # Cleanup logic can be added here if needed
            pass

    async def _get_memory_instance(self, user_id: str) -> Optional[Any]:
        """Get or create memory instance for user with lazy loading and timeouts."""
        if not self.available:
            logger.warning(f"Memory service not available for user {user_id}")
            return None

        # Use per-user lock to prevent concurrent initialization
        if user_id not in self._initialization_locks:
            self._initialization_locks[user_id] = asyncio.Lock()

        async with self._initialization_locks[user_id]:
            # Double-check pattern - instance might have been created while waiting for lock
            if user_id in self._memory_instances:
                return self._memory_instances[user_id]

            try:
                logger.info(f"🔄 Initializing memory instance for user {user_id}")
                start_time = time.time()
                
                # Create ChromaDB directory structure asynchronously to avoid blocking
                chroma_path = f"./memory_data/chroma_db_{user_id}"
                await asyncio.get_event_loop().run_in_executor(
                    None, self._create_directory_structure, chroma_path
                )
                
                # Initialize AsyncMemory with OpenRouter LLM and chroma vector store
                config = {
                    "vector_store": {
                        "provider": "chroma",
                        "config": {
                            "collection_name": f"user_{user_id}",
                            "path": chroma_path
                        }
                    },
                    "llm": {
                        "provider": "openai",
                        "config": {
                            "model": "meta-llama/llama-3.1-70b-instruct",
                            "api_key": os.getenv("OPENROUTER_API_KEY", "test"),
                            "openai_base_url": "https://openrouter.ai/api/v1"
                        }
                    },
                    "embedder": {
                        "provider": "openai",
                        "config": {
                            "model": "text-embedding-3-small",
                            "api_key": os.getenv("OPENROUTER_API_KEY", "test"),
                            "openai_base_url": "https://openrouter.ai/api/v1"
                        }
                    },
                    "version": "v1.1"
                }
                
                # Use timeout to prevent blocking
                memory_instance = await asyncio.wait_for(
                    AsyncMemory.from_config(config),
                    timeout=MEMORY_INIT_TIMEOUT
                )
                
                self._memory_instances[user_id] = memory_instance
                init_time = time.time() - start_time
                logger.info(f"✅ Memory instance for user {user_id} initialized in {init_time:.3f}s")
                
                return memory_instance
                
            except asyncio.TimeoutError:
                logger.error(f"❌ Memory initialization timeout for user {user_id} after {MEMORY_INIT_TIMEOUT}s")
                return None
            except Exception as e:
                logger.error(f"❌ Failed to initialize memory for user {user_id}: {str(e)}", exc_info=True)
                return None

    async def add_memory(self, user_id: str, content: str, metadata: Optional[Dict[str, Any]] = None) -> str:
        """Add memory for user using mem0's intelligent extraction.

        Args:
            user_id: User identifier
            content: Memory content to store (mem0 will extract facts automatically)
            metadata: Additional metadata

        Returns:
            Memory ID
        """
        if not self.available:
            logger.warning(f"Memory service not available, cannot add memory for user {user_id}")
            raise RuntimeError("Memory service is not available (mem0 not installed)")

        try:
            logger.info(f"🔄 Adding memory for user {user_id}, content length: {len(content)}")
            start_time = time.time()
            
            memory = await asyncio.wait_for(
                self._get_memory_instance(user_id),
                timeout=MEMORY_INIT_TIMEOUT
            )
            
            if memory is None:
                raise RuntimeError("Failed to initialize memory instance")

            # Use async mem0 methods with timeout
            result = await asyncio.wait_for(
                memory.add(
                    content,
                    user_id=user_id,
                    metadata=metadata or {}
                ),
                timeout=MEMORY_OP_TIMEOUT
            )
            
            add_time = time.time() - start_time
            memory_id = result["id"] if isinstance(result, dict) and "id" in result else str(result)
            logger.info(f"✅ Memory added for user {user_id} in {add_time:.3f}s, id: {memory_id}")
            
            return memory_id
            
        except asyncio.TimeoutError:
            logger.error(f"❌ Timeout adding memory for user {user_id} after {MEMORY_OP_TIMEOUT}s")
            raise RuntimeError(f"Memory operation timed out after {MEMORY_OP_TIMEOUT}s")
        except Exception as e:
            logger.error(f"❌ Failed to add memory for user {user_id}: {str(e)}", exc_info=True)
            raise RuntimeError(f"Failed to add memory: {str(e)}")

    def _should_save_to_memory(self, user_message: str, ai_response: str) -> bool:
        """Determine if conversation contains meaningful information worth saving."""
        # Normalize message for analysis
        message_lower = user_message.lower().strip()
        
        # Skip very short messages
        if len(user_message.strip()) < 3:
            return False
            
        # Skip common greetings and simple responses
        greeting_patterns = [
            'привет', 'пока', 'hello', 'hi', 'bye', 'спасибо', 'thanks', 'ok', 'окей',
            'да', 'нет', 'yes', 'no', 'хорошо', 'плохо', 'отлично', 'круто', 'wow'
        ]
        
        # Check if message is just a greeting
        if any(pattern in message_lower for pattern in greeting_patterns) and len(message_lower) < 20:
            return False
            
        # Skip if AI response doesn't contain substantial information
        if len(ai_response.strip()) < 10:
            return False
            
        # Check for meaningful content indicators - expanded for nuanced conversations
        meaningful_indicators = [
            # Direct preferences & actions
            'люблю', 'не люблю', 'хочу', 'планирую', 'работаю', 'изучаю', 'делаю',
            'интересуюсь', 'нравится', 'занимаюсь', 'умею', 'знаю', 'помню',
            
            # Thoughts & reflections
            'думаю', 'считаю', 'полагаю', 'предполагаю', 'размышляю', 'сомневаюсь',
            'мне кажется', 'по-моему', 'на мой взгляд', 'по моему мнению',
            
            # Experience & past events
            'сталкивался', 'пробовал', 'случалось', 'бывает', 'приходилось',
            'испытывал', 'переживал', 'сталкиваюсь', 'проходил через',
            
            # Emotions & feelings
            'расстраивает', 'радует', 'волнует', 'беспокоит', 'злит', 'удивляет',
            'впечатляет', 'разочаровывает', 'вдохновляет', 'мотивирует',
            
            # Future plans & intentions
            'намерен', 'собираюсь', 'планирую', 'надеюсь', 'мечтаю', 'стремлюсь',
            'хочу стать', 'буду', 'попробую', 'постараюсь',
            
            # Problems & concerns
            'проблема', 'беспокоюсь', 'переживаю', 'сложно', 'трудно', 'мешает',
            'не получается', 'застрял', 'не понимаю', 'запутался',
            
            # States & conditions
            'устал', 'взволнован', 'напряжен', 'счастлив', 'грустный', 'злой',
            'обеспокоен', 'заинтересован', 'мотивирован', 'подавлен',
            
            # Comparisons & evaluations
            'лучше', 'хуже', 'предпочитаю', 'выбираю', 'сравниваю', 'отличается',
            'похоже', 'напоминает', 'как будто', 'словно',
            
            # Conditional thoughts
            'если бы', 'когда', 'в случае', 'при условии', 'допустим', 'представь',
            
            # Personal context
            'у меня', 'со мной', 'в моей', 'мой опыт', 'моя ситуация', 'лично я',
            'что касается меня', 'в моем случае', 'по моему опыту'
        ]
        
        # Save if contains personal preferences, facts, or detailed information
        if any(indicator in message_lower for indicator in meaningful_indicators):
            return True
            
        # Save longer, more detailed messages
        if len(user_message.strip()) > 30:
            return True
            
        return False

    async def add_conversation(self, user_id: str, user_message: str, ai_response: str) -> str:
        """Add conversation to memory - mem0 will extract important facts about user.

        Args:
            user_id: User identifier
            user_message: What user said
            ai_response: How AI responded

        Returns:
            Memory ID
        """
        if not self.available:
            logger.warning(f"Memory service not available, cannot add conversation for user {user_id}")
            raise RuntimeError("Memory service is not available (mem0 not installed)")

        # Check if conversation worth saving
        if not self._should_save_to_memory(user_message, ai_response):
            logger.info(f"🚫 Skipping memory save - conversation not meaningful: '{user_message[:50]}...'")
            return "skipped"

        try:
            logger.info(f"💬 Adding meaningful conversation for user {user_id}, msg len: {len(user_message)}, response len: {len(ai_response)}")
            start_time = time.time()
            
            # Create conversation format that mem0 can analyze
            messages = [
                {"role": "user", "content": user_message},
                {"role": "assistant", "content": ai_response}
            ]

            memory = await asyncio.wait_for(
                self._get_memory_instance(user_id),
                timeout=MEMORY_INIT_TIMEOUT
            )
            
            if memory is None:
                raise RuntimeError("Failed to initialize memory instance")

            # Use async mem0 methods with timeout
            result = await asyncio.wait_for(
                memory.add(
                    messages,
                    user_id=user_id
                ),
                timeout=MEMORY_OP_TIMEOUT
            )
            
            add_time = time.time() - start_time
            memory_id = result["id"] if isinstance(result, dict) and "id" in result else str(result)
            logger.info(f"✅ Conversation added for user {user_id} in {add_time:.3f}s, id: {memory_id}")
            
            return memory_id
            
        except asyncio.TimeoutError:
            logger.error(f"❌ Timeout adding conversation for user {user_id} after {MEMORY_OP_TIMEOUT}s")
            raise RuntimeError(f"Memory operation timed out after {MEMORY_OP_TIMEOUT}s")
        except Exception as e:
            logger.error(f"❌ Failed to add conversation for user {user_id}: {str(e)}", exc_info=True)
            raise RuntimeError(f"Failed to add conversation: {str(e)}")

    async def get_memory(self, user_id: str, query: Optional[str] = None, page: int = 1, page_size: int = 10) -> List[Dict[str, Any]]:
        """Retrieve relevant memories for user.

        Args:
            user_id: User identifier
            query: Query to search memories (optional)
            page: Page number for pagination
            page_size: Number of items per page

        Returns:
            List of memory items
        """
        if not self.available:
            logger.warning(f"Memory service not available for user {user_id}")
            return []  # Graceful degradation - return empty list

        try:
            logger.info(f"🔍 Retrieving memories for user {user_id}, query: {query}, page: {page}, page_size: {page_size}")
            start_time = time.time()
            
            memory = await asyncio.wait_for(
                self._get_memory_instance(user_id),
                timeout=MEMORY_INIT_TIMEOUT
            )
            
            if memory is None:
                logger.warning(f"Could not init memory for user {user_id}")
                return []

            # Use async mem0 methods with timeout
            if query:
                results = await asyncio.wait_for(
                    memory.search(
                        query,
                        user_id=user_id,
                        limit=page_size
                    ),
                    timeout=MEMORY_OP_TIMEOUT
                )
            else:
                # Fetch all and slice manually to ensure pagination works regardless of mem0 version
                all_results = await asyncio.wait_for(
                    memory.get_all(user_id=user_id),
                    timeout=MEMORY_OP_TIMEOUT
                )
                
                # Handle different return types
                if isinstance(all_results, dict) and "results" in all_results:
                    all_memories = all_results["results"]
                elif isinstance(all_results, list):
                    all_memories = all_results
                else:
                    all_memories = []
                
                # Sort by created_at descending (newest first)
                try:
                    all_memories.sort(
                        key=lambda x: x.get("created_at", "") if isinstance(x, dict) else "",
                        reverse=True
                    )
                except Exception as e:
                    logger.warning(f"Failed to sort memories: {e}")

                # Manual pagination
                start_idx = (page - 1) * page_size
                end_idx = start_idx + page_size
                results = all_memories[start_idx:end_idx]
                
                retrieval_time = time.time() - start_time
                logger.info(f"✅ Retrieved {len(results)} memories (from {len(all_memories)} total) for user {user_id} in {retrieval_time:.3f}s")
                
                return results
            
        except asyncio.TimeoutError:
            logger.error(f"❌ Timeout retrieving memories for user {user_id} after {MEMORY_OP_TIMEOUT}s")
            return []
        except Exception as e:
            logger.error(f"❌ Error retrieving memories for user {user_id}: {e}", exc_info=True)
            return []

    async def delete_memory(self, user_id: str, memory_id: str) -> bool:
        """Delete specific memory by ID.

        Args:
            user_id: User identifier
            memory_id: Memory ID to delete

        Returns:
            True if deleted successfully
        """
        if not self.available:
            logger.warning(f"Memory service not available for delete operation, user {user_id}")
            return False  # Graceful degradation

        try:
            logger.info(f"🗑️ Deleting memory {memory_id} for user {user_id}")
            start_time = time.time()
            
            memory = await asyncio.wait_for(
                self._get_memory_instance(user_id),
                timeout=MEMORY_INIT_TIMEOUT
            )
            
            if memory is None:
                logger.warning(f"Could not init memory for user {user_id}")
                return False

            # Use async mem0 methods with timeout
            # Note: mem0's delete method doesn't take user_id, but the instance is already scoped to the user
            # via collection_name in _get_memory_instance.
            # However, we need to ensure we're not swallowing errors.
            await asyncio.wait_for(
                memory.delete(memory_id),
                timeout=MEMORY_OP_TIMEOUT
            )
            
            delete_time = time.time() - start_time
            logger.info(f"✅ Memory {memory_id} deleted for user {user_id} in {delete_time:.3f}s")
            return True
            
        except asyncio.TimeoutError:
            logger.error(f"❌ Timeout deleting memory {memory_id} for user {user_id} after {MEMORY_OP_TIMEOUT}s")
            return False
        except Exception as e:
            logger.error(f"❌ Error deleting memory {memory_id} for user {user_id}: {e}", exc_info=True)
            return False

    async def get_all_memories(self, user_id: str) -> List[Dict[str, Any]]:
        """Get all memories for user.

        Args:
            user_id: User identifier

        Returns:
            List of all memory items
        """
        if not self.available:
            logger.warning(f"Memory service not available for get_all, user {user_id}")
            return []  # Graceful degradation

        try:
            logger.info(f"📋 Getting all memories for user {user_id}")
            start_time = time.time()
            
            memory = await asyncio.wait_for(
                self._get_memory_instance(user_id),
                timeout=MEMORY_INIT_TIMEOUT
            )
            
            if memory is None:
                logger.warning(f"Could not init memory for user {user_id}")
                return []

            # Use async mem0 methods with timeout
            results = await asyncio.wait_for(
                memory.get_all(user_id=user_id),
                timeout=MEMORY_OP_TIMEOUT
            )
            
            formatted_results = results if isinstance(results, list) else []
            retrieval_time = time.time() - start_time
            logger.info(f"✅ Retrieved all {len(formatted_results)} memories for user {user_id} in {retrieval_time:.3f}s")
            
            return formatted_results
            
        except asyncio.TimeoutError:
            logger.error(f"❌ Timeout getting all memories for user {user_id} after {MEMORY_OP_TIMEOUT}s")
            return []
        except Exception as e:
            logger.error(f"❌ Error getting all memories for user {user_id}: {e}", exc_info=True)
            return []


# Global instance
_memory_service: Optional[MemoryService] = None


def get_memory_service() -> MemoryService:
    """Get global memory service instance."""
    if _memory_service is None:
        raise RuntimeError("Memory service not initialized")
    return _memory_service


def init_memory_service(config: Mem0Config) -> MemoryService:
    """Initialize global memory service."""
    global _memory_service
    _memory_service = MemoryService(config)
    return _memory_service