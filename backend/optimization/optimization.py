from datetime import datetime
from qdrant_client import QdrantClient
from qdrant_client.models import OptimizersConfigDiff, HnswConfigDiff

# Initialize Qdrant client
client = QdrantClient(url="http://localhost:6333")

# Choose optimization strategy
optimization_type = "balanced"  # or "max_performance"

# Log file
log_file = "qdrant_optimization_log.txt"

def log(message):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(message)
    with open(log_file, "a", encoding="utf-8") as f:
        f.write(f"{timestamp} - {message}\n")

# Get all collections
collections = client.get_collections().collections
log(f"Found collections: {[c.name for c in collections]}")

for col in collections:
    name = col.name
    log(f"\nOptimizing collection: {name}")

    try:
        col_info = client.get_collection(name)
        point_count = col_info.vectors_count or 0

        # Dynamic optimization configuration
        if optimization_type == "max_performance":
            default_segment_number = 1
            max_segment_size = max(10_000_000, point_count // 2)
            m, ef_construct = 16, 200
        else:  # balanced
            if point_count < 1_000_000:
                default_segment_number, max_segment_size = 2, 5_000_000
            elif point_count < 5_000_000:
                default_segment_number, max_segment_size = 4, 8_000_000
            else:
                default_segment_number, max_segment_size = 6, 10_000_000
            m, ef_construct = 16, 100

        optimizer_config = OptimizersConfigDiff(
            default_segment_number=default_segment_number,
            max_segment_size=max_segment_size
        )
        hnsw_config = HnswConfigDiff(m=m, ef_construct=ef_construct)

        # Apply optimization parameters (triggers background optimization)
        client.update_collection(name, optimizers_config=optimizer_config)
        client.update_collection(name, hnsw_config=hnsw_config)
        log(f"[INFO] Optimization parameters applied for {name} "
            f"(Segments: {default_segment_number}, Max Size: {max_segment_size})")

    except Exception as e:
        log(f"[ERROR] Optimization failed for {name}: {e}")

log("\n[INFO] All collections updated successfully! Qdrant will optimize in background.")
