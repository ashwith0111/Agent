import asyncio
import threading

_loop = None

def start_loop():
    global _loop
    _loop=asyncio.new_event_loop()
    threading.Thread(target=_loop.run_forever,daemon=True).start()

def _run(coroutine):
    return asyncio.run_coroutine_threadsafe(coroutine,_loop)

async def square(n):
    print(f"  [running on {threading.current_thread().name}]")
    await asyncio.sleep(0.3)
    return n * n

start_loop()
print(f"[calling from {threading.current_thread().name}]")
print("Result 1:", _run(square(4)))
print("Result 2:", _run(square(9)))