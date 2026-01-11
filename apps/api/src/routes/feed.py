from __future__ import annotations

from datetime import datetime
from typing import Optional, List
from uuid import UUID

from fastapi import APIRouter, HTTPException, Depends, Query
from pydantic import BaseModel

from apps.api.src.domain.models import User, Post, Like, Follow
from apps.api.src.routes.security import get_current_user


class PostOut(BaseModel):
    id: UUID
    user: dict  # {id, username, avatarUrl}
    contentType: str
    caption: Optional[str]
    mediaUrl: Optional[str]
    likesCount: int
    commentsCount: int
    isLiked: bool
    createdAt: datetime


class CreatePostIn(BaseModel):
    contentType: str  # text, image, video
    caption: Optional[str] = None
    mediaS3Key: Optional[str] = None
    generationMetadata: Optional[dict] = None


router = APIRouter(prefix="/api", tags=["feed"])


@router.get("/feed/")
async def get_feed(
    current_user: User = Depends(get_current_user),
    limit: int = Query(default=20, le=100)
) -> List[PostOut]:
    """Получить ленту постов (публичные посты всех пользователей)"""
    
    # Получаем публичные посты, отсортированные по дате
    posts = await Post.filter(is_public=True).order_by('-created_at').limit(limit).prefetch_related('user')
    
    result = []
    for post in posts:
        # Проверяем, лайкнул ли текущий пользователь этот пост
        is_liked = await Like.filter(user_id=current_user.id, post_id=post.id).exists()
        
        result.append(PostOut(
            id=post.id,
            user={
                'id': str(post.user.id),
                'username': post.user.username or 'user',
                'avatarUrl': post.user.avatar_url
            },
            contentType=post.content_type,
            caption=post.caption,
            mediaUrl=f"/api/media/{post.media_s3_key}" if post.media_s3_key else None,
            likesCount=post.likes_count,
            commentsCount=post.comments_count,
            isLiked=is_liked,
            createdAt=post.created_at
        ))
    
    return result


@router.post("/posts/")
async def create_post(
    payload: CreatePostIn,
    current_user: User = Depends(get_current_user)
) -> PostOut:
    """Создать новый пост"""
    
    post = await Post.create(
        user_id=current_user.id,
        content_type=payload.contentType,
        caption=payload.caption,
        media_s3_key=payload.mediaS3Key,
        generation_metadata=payload.generationMetadata,
        is_public=True
    )
    
    await post.fetch_related('user')
    
    return PostOut(
        id=post.id,
        user={
            'id': str(post.user.id),
            'username': post.user.username or 'user',
            'avatarUrl': post.user.avatar_url
        },
        contentType=post.content_type,
        caption=post.caption,
        mediaUrl=f"/api/media/{post.media_s3_key}" if post.media_s3_key else None,
        likesCount=0,
        commentsCount=0,
        isLiked=False,
        createdAt=post.created_at
    )


@router.post("/posts/{post_id}/like")
async def toggle_like(
    post_id: UUID,
    current_user: User = Depends(get_current_user)
):
    """Поставить/убрать лайк с поста"""
    
    post = await Post.get_or_none(id=post_id)
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    
    # Проверяем, есть ли уже лайк
    existing_like = await Like.get_or_none(user_id=current_user.id, post_id=post_id)
    
    if existing_like:
        # Убираем лайк
        await existing_like.delete()
        post.likes_count = max(0, post.likes_count - 1)
        await post.save()
        return {"action": "unliked", "likesCount": post.likes_count}
    else:
        # Добавляем лайк
        await Like.create(user_id=current_user.id, post_id=post_id)
        post.likes_count += 1
        await post.save()
        return {"action": "liked", "likesCount": post.likes_count}


@router.post("/users/{user_id}/follow")
async def toggle_follow(
    user_id: UUID,
    current_user: User = Depends(get_current_user)
):
    """Подписаться/отписаться от пользователя"""
    
    if str(user_id) == str(current_user.id):
        raise HTTPException(status_code=400, detail="Cannot follow yourself")
    
    target_user = await User.get_or_none(id=user_id)
    if not target_user:
        raise HTTPException(status_code=404, detail="User not found")
    
    # Проверяем, есть ли уже подписка
    existing_follow = await Follow.get_or_none(
        follower_id=current_user.id,
        following_id=user_id
    )
    
    if existing_follow:
        # Отписываемся
        await existing_follow.delete()
        return {"action": "unfollowed"}
    else:
        # Подписываемся
        await Follow.create(
            follower_id=current_user.id,
            following_id=user_id
        )
        return {"action": "followed"}


@router.get("/users/{user_id}/posts")
async def get_user_posts(
    user_id: UUID,
    current_user: User = Depends(get_current_user),
    limit: int = Query(default=20, le=100)
) -> List[PostOut]:
    """Получить посты конкретного пользователя"""
    
    posts = await Post.filter(
        user_id=user_id,
        is_public=True
    ).order_by('-created_at').limit(limit).prefetch_related('user')
    
    result = []
    for post in posts:
        is_liked = await Like.filter(user_id=current_user.id, post_id=post.id).exists()
        
        result.append(PostOut(
            id=post.id,
            user={
                'id': str(post.user.id),
                'username': post.user.username or 'user',
                'avatarUrl': post.user.avatar_url
            },
            contentType=post.content_type,
            caption=post.caption,
            mediaUrl=f"/api/media/{post.media_s3_key}" if post.media_s3_key else None,
            likesCount=post.likes_count,
            commentsCount=post.comments_count,
            isLiked=is_liked,
            createdAt=post.created_at
        ))
    
    return result