import inspect
try:
    from mem0 import AsyncMemory
    print("AsyncMemory.delete signature:", inspect.signature(AsyncMemory.delete))
    print("AsyncMemory.delete docstring:", AsyncMemory.delete.__doc__)
except ImportError:
    print("mem0 not installed")
except Exception as e:
    print(f"Error: {e}")