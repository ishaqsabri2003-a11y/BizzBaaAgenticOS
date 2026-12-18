from dataclasses import dataclass
from database.database import DatabaseManager


@dataclass
class SimProcess:
    pid: int
    name: str
    arrival: int
    burst: int
    priority: int = 1


class OSSimulationEngine:
    """Academic OS simulation engine for scheduling, memory, deadlocks, and VFS."""

    @staticmethod
    def schedule_cpu(processes: list[SimProcess], algo: str = "FCFS", quantum: int = 2) -> dict:
        procs = sorted([SimProcess(**vars(p)) for p in processes], key=lambda x: x.arrival)
        time = 0
        gantt = []
        completed = []

        if algo == "FCFS":
            for p in procs:
                if time < p.arrival:
                    time = p.arrival
                start = time
                time += p.burst
                gantt.append((p.name, start, time))
                tat = time - p.arrival
                wt = tat - p.burst
                completed.append({"pid": p.pid, "name": p.name, "wt": wt, "tat": tat})

        elif algo == "SJF":
            remaining = procs[:]
            while remaining:
                available = [p for p in remaining if p.arrival <= time]
                if not available:
                    time = remaining[0].arrival
                    continue
                nxt = min(available, key=lambda x: x.burst)
                remaining.remove(nxt)
                start = time
                time += nxt.burst
                gantt.append((nxt.name, start, time))
                tat = time - nxt.arrival
                wt = tat - nxt.burst
                completed.append({"pid": nxt.pid, "name": nxt.name, "wt": wt, "tat": tat})

        elif algo == "RR":
            rem_burst = {p.pid: p.burst for p in procs}
            queue = []
            idx = 0
            while idx < len(procs) or queue:
                while idx < len(procs) and procs[idx].arrival <= time:
                    queue.append(procs[idx])
                    idx += 1
                if not queue:
                    time = procs[idx].arrival
                    continue
                curr = queue.pop(0)
                run_for = min(quantum, rem_burst[curr.pid])
                start = time
                time += run_for
                rem_burst[curr.pid] -= run_for
                gantt.append((curr.name, start, time))
                while idx < len(procs) and procs[idx].arrival <= time:
                    queue.append(procs[idx])
                    idx += 1
                if rem_burst[curr.pid] > 0:
                    queue.append(curr)
                else:
                    tat = time - curr.arrival
                    wt = tat - curr.burst
                    completed.append({"pid": curr.pid, "name": curr.name, "wt": wt, "tat": tat})

        avg_wt = round(sum(c["wt"] for c in completed) / max(len(completed), 1), 2)
        avg_tat = round(sum(c["tat"] for c in completed) / max(len(completed), 1), 2)
        return {"gantt": gantt, "metrics": completed, "avg_wt": avg_wt, "avg_tat": avg_tat}

    @staticmethod
    def allocate_memory(blocks: list[int], requests: list[int], strategy: str = "First Fit") -> list[dict]:
        mem = blocks[:]
        allocation = []
        for idx, req in enumerate(requests):
            chosen = -1
            if strategy == "First Fit":
                for i, b in enumerate(mem):
                    if b >= req:
                        chosen = i
                        break
            elif strategy == "Best Fit":
                candidates = [(i, b) for i, b in enumerate(mem) if b >= req]
                if candidates:
                    chosen = min(candidates, key=lambda x: x[1])[0]
            if chosen != -1:
                mem[chosen] -= req
                allocation.append({"process": f"P{idx+1}", "size": req, "block": chosen, "rem": mem[chosen]})
            else:
                allocation.append({"process": f"P{idx+1}", "size": req, "block": "Unallocated", "rem": "-"})
        return allocation

    @staticmethod
    def bankers_safety(available: list[int], max_need: list[list[int]], allocated: list[list[int]]) -> tuple[bool, list[int]]:
        n = len(allocated)
        m = len(available)
        need = [[max_need[i][j] - allocated[i][j] for j in range(m)] for i in range(n)]
        work = available[:]
        finish = [False] * n
        safe_seq = []

        while len(safe_seq) < n:
            progressed = False
            for i in range(n):
                if not finish[i] and all(need[i][j] <= work[j] for j in range(m)):
                    for j in range(m):
                        work[j] += allocated[i][j]
                    finish[i] = True
                    safe_seq.append(i)
                    progressed = True
            if not progressed:
                return False, []
        return True, safe_seq

    @staticmethod
    def disk_schedule(requests: list[int], head: int, algo: str = "SSTF") -> dict:
        order = [head]
        pending = requests[:]
        curr = head
        total_movement = 0

        if algo == "FCFS":
            for r in pending:
                total_movement += abs(curr - r)
                curr = r
                order.append(curr)
        elif algo == "SSTF":
            while pending:
                nxt = min(pending, key=lambda r: abs(curr - r))
                total_movement += abs(curr - nxt)
                curr = nxt
                order.append(curr)
                pending.remove(nxt)
        return {"sequence": order, "total_movement": total_movement}


class VirtualFileSystem:
    def __init__(self, db: DatabaseManager):
        self.db = db
        self._bootstrap()

    def _bootstrap(self):
        defaults = [
            ("/", "/", 1, "", "root", "rwxr-xr-x"),
            ("/home", "home", 1, "", "root", "rwxr-xr-x"),
            ("/home/Documents", "Documents", 1, "", "admin", "rwxr-xr-x"),
            ("/home/Documents/welcome.txt", "welcome.txt", 0, "Welcome to BizBaa OS v2.0!\nEight Inspirations. One Experience.", "admin", "rw-r--r--"),
            ("/home/Documents/architecture.md", "architecture.md", 0, "# BizBaa OS Layers\n1. Shell\n2. Services\n3. Apps\n4. OS Engine\n5. Security", "admin", "rw-r--r--"),
        ]
        for path, name, is_dir, content, owner, perm in defaults:
            if not self.db.fetch_one("SELECT id FROM virtual_files WHERE path = ?", (path,)):
                self.db.execute(
                    "INSERT INTO virtual_files (path, name, is_dir, content, owner, permissions) VALUES (?, ?, ?, ?, ?, ?)",
                    (path, name, is_dir, content, owner, perm),
                )

    def list_dir(self, directory: str) -> list[dict]:
        rows = self.db.fetch_all("SELECT * FROM virtual_files WHERE path != '/'")
        prefix = directory.rstrip("/") + "/"
        results = []
        for r in rows:
            p = r["path"]
            if p.startswith(prefix) and "/" not in p[len(prefix):]:
                results.append(dict(r))
        return results

    def create_node(self, path: str, is_dir: bool, owner: str, content: str = "") -> bool:
        name = path.rstrip("/").split("/")[-1]
        if self.db.fetch_one("SELECT id FROM virtual_files WHERE path = ?", (path,)):
            return False
        self.db.execute(
            "INSERT INTO virtual_files (path, name, is_dir, content, owner) VALUES (?, ?, ?, ?, ?)",
            (path, name, 1 if is_dir else 0, content, owner),
        )
        return True

    def delete_node(self, path: str):
        self.db.execute("DELETE FROM virtual_files WHERE path = ? OR path LIKE ?", (path, f"{path}/%"))