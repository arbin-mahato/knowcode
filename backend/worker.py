from rq import SimpleWorker

from app.queue.redis import redis_client

# Define queues to listen to
listen_queues = ["indexing", "investigation", "default"]


def start_worker():
    print(f"[*] KnowCode Worker started listening on queues: {', '.join(listen_queues)}")
    worker = SimpleWorker(listen_queues, connection=redis_client)
    worker.work()


if __name__ == "__main__":
    start_worker()
