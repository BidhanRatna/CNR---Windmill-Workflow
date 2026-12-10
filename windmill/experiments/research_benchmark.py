import math
import random
import time
import platform
import socket


def main(
    samples: int = 3_000_000,
    batches: int = 12,
    seed: int = 42,
    experiment_name: str = "CNR Juniper Benchmark Test",
) -> dict:

    if samples <= 0:
        return {
            "status": "failed",
            "error": "samples must be greater than 0",
        }

    if batches <= 0:
        return {
            "status": "failed",
            "error": "batches must be greater than 0",
        }

    random.seed(seed)

    print(f"Starting experiment: {experiment_name}")
    print(f"Samples: {samples}")
    print(f"Batches: {batches}")
    print(f"Seed: {seed}")
    print()

    start_time = time.perf_counter()

    inside_circle = 0
    processed = 0

    batch_size = samples // batches
    remainder = samples % batches

    for batch in range(batches):
        current_batch_size = batch_size

        if batch == batches - 1:
            current_batch_size += remainder

        batch_inside = 0
        batch_start = time.perf_counter()

        for _ in range(current_batch_size):
            x = random.random()
            y = random.random()

            if x * x + y * y <= 1:
                batch_inside += 1

        inside_circle += batch_inside
        processed += current_batch_size

        batch_elapsed = time.perf_counter() - batch_start

        current_pi = 4 * inside_circle / processed

        print(
            f"Batch {batch + 1}/{batches} complete | "
            f"processed={processed:,} | "
            f"pi≈{current_pi:.8f} | "
            f"batch_time={batch_elapsed:.3f}s"
        )

    total_time = time.perf_counter() - start_time

    estimated_pi = 4 * inside_circle / samples
    absolute_error = abs(math.pi - estimated_pi)

    samples_per_second = (
        samples / total_time
        if total_time > 0
        else 0
    )

    print()
    print("Benchmark complete")
    print(f"Estimated pi: {estimated_pi}")
    print(f"Actual pi: {math.pi}")
    print(f"Absolute error: {absolute_error}")
    print(f"Runtime: {total_time:.3f}s")
    print(
        f"Throughput: "
        f"{samples_per_second:,.0f} samples/sec"
    )

    return {
        "status": "success",
        "experiment_name": experiment_name,
        "samples": samples,
        "batches": batches,
        "seed": seed,
        "estimated_pi": round(estimated_pi, 10),
        "actual_pi": round(math.pi, 10),
        "absolute_error": round(absolute_error, 10),
        "runtime_seconds": round(total_time, 4),
        "samples_per_second": round(
            samples_per_second,
            2,
        ),
        "hostname": socket.gethostname(),
        "python_version": platform.python_version(),
    }
