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
    @staticmethod
    def schedule_cpu(processes: list[SimProcess], algo: str = "FCFS", quantum: int = 2) -> dict:
        procs = sorted([SimProcess(**vars(p)) for p in processes], key=lambda x: x.arrival)
        time, gantt, completed = 0, [], []

        if algo in ("FCFS", "SJF", "Priority"):
            rem = procs[:]
            while rem:
                avail = [p for p in rem if p.arrival <= time]
                if not avail:
                    time = rem[0].arrival
                    continue
                if algo == "FCFS":
                    nxt = avail[0]
                elif algo == "SJF":
                    nxt = min(avail, key=lambda p: p.burst)
                else:
                    nxt = min(avail, key=lambda p: p.priority)
                rem.remove(nxt)
                gantt.append((nxt.name, time, time + nxt.burst))
                time += nxt.burst
                tat = time - nxt.arrival
                completed.append({"name": nxt.name, "wt": tat - nxt.burst, "tat": tat})

        elif algo == "SRTF":
            rem_b = {p.pid: p.burst for p in procs}
            done = 0
            while done < len(procs):
                avail = [p for p in procs if p.arrival <= time and rem_b[p.pid] > 0]
                if not avail:
                    time += 1
                    continue
                nxt = min(avail, key=lambda p: rem_b[p.pid])
                gantt.append((nxt.name, time, time + 1))
                rem_b[nxt.pid] -= 1
                time += 1
                if rem_b[nxt.pid] == 0:
                    done += 1
                    tat = time - nxt.arrival
                    completed.append({"name": nxt.name, "wt": tat - nxt.burst, "tat": tat})

        elif algo == "RR":
            rem_b = {p.pid: p.burst for p in procs}
            queue, idx = [], 0
            while idx < len(procs) or queue:
                while idx < len(procs) and procs[idx].arrival <= time:
                    queue.append(procs[idx])
                    idx += 1
                if not queue:
                    time = procs[idx].arrival
                    continue
                curr = queue.pop(0)
                run = min(quantum, rem_b[curr.pid])
                gantt.append((curr.name, time, time + run))
                time += run
                rem_b[curr.pid] -= run
                while idx < len(procs) and procs[idx].arrival <= time:
                    queue.append(procs[idx])
                    idx += 1
                if rem_b[curr.pid] > 0:
                    queue.append(curr)
                else:
                    tat = time - curr.arrival
                    completed.append({"name": curr.name, "wt": tat - curr.burst, "tat": tat})

        avg_wt = round(sum(c["wt"] for c in completed) / max(len(completed), 1), 2)
        avg_tat = round(sum(c["tat"] for c in completed) / max(len(completed), 1), 2)
        return {"gantt": gantt, "avg_wt": avg_wt, "avg_tat": avg_tat}

    @staticmethod
    def allocate_memory(blocks: list[int], requests: list[int], strategy: str = "First Fit") -> list[dict]:
        mem = blocks[:]
        out = []
        for i, req in enumerate(requests):
            idx = -1
            valid = [(j, b) for j, b in enumerate(mem) if b >= req]
            if valid:
                if strategy == "First Fit":
                    idx = valid[0][0]
                elif strategy == "Best Fit":
                    idx = min(valid, key=lambda x: x[1])[0]
                elif strategy == "Worst Fit":
                    idx = max(valid, key=lambda x: x[1])[0]
            if idx != -1:
                mem[idx] -= req
                out.append({"proc": f"P{i+1}", "req": req, "block": idx, "left": mem[idx]})
            else:
                out.append({"proc": f"P{i+1}", "req": req, "block": "None", "left": "-"})
        return out

    @staticmethod
    def page_replacement(pages: list[int], frames_count: int, algo: str = "FIFO") -> dict:
        frames, faults = [], 0
        for i, page in enumerate(pages):
            if page in frames:
                if algo == "LRU":
                    frames.remove(page)
                    frames.append(page)
                continue
            faults += 1
            if len(frames) < frames_count:
                frames.append(page)
            else:
                if algo in ("FIFO", "LRU"):
                    frames.pop(0)
                elif algo == "Optimal":
                    future = pages[i + 1:]
                    victim = max(frames, key=lambda f: future.index(f) if f in future else 9999)
                    frames.remove(victim)
                frames.append(page)
        return {"faults": faults, "final_frames": frames}

    @staticmethod
    def bankers_safety(available: list[int], max_need: list[list[int]], allocated: list[list[int]]) -> tuple[bool, list[int]]:
        n, m = len(allocated), len(available)
        need = [[max_need[i][j] - allocated[i][j] for j in range(m)] for i in range(n)]
        work, finish, seq = available[:], [False] * n, []
        while len(seq) < n:
            moved = False
            for i in range(n):
                if not finish[i] and all(need[i][j] <= work[j] for j in range(m)):
                    for j in range(m):
                        work[j] += allocated[i][j]
                    finish[i] = True
                    seq.append(i)
                    moved = True
            if not moved:
                return False, []
        return True, seq

    @staticmethod
    def disk_schedule(requests: list[int], head: int, algo: str = "SSTF") -> dict:
        order, curr, total = [head], head, 0
        pending = requests[:]
        if algo == "FCFS":
            for r in pending:
                total += abs(curr - r)
                curr = r
                order.append(curr)
        elif algo == "SSTF":
            while pending:
                nxt = min(pending, key=lambda r: abs(curr - r))
                total += abs(curr - nxt)
                curr = nxt
                order.append(curr)
                pending.remove(nxt)
        elif algo in ("SCAN", "C-SCAN"):
            left = sorted([r for r in pending if r < head], reverse=True)
            right = sorted([r for r in pending if r >= head])
            seq = right + left if algo == "SCAN" else right + sorted(left)
            for r in seq:
                total += abs(curr - r)
                curr = r
                order.append(curr)
        return {"sequence": order, "total_movement": total}


class VirtualFileSystem:
    def __init__(self, db: DatabaseManager):
        self.db = db
        defaults = [
            ("/", "/", 1, "", "root", "rwxr-xr-x"),
            ("/home", "home", 1, "", "root", "rwxr-xr-x"),
            ("/home/Documents", "Documents", 1, "", "admin", "rwxr-xr-x"),
            ("/home/Documents/readme.txt", "readme.txt", 0, "BizBaa OS v2.0\nEight Inspirations. One Experience.", "admin", "rw-r--r--"),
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
        return [dict(r) for r in rows if r["path"].startswith(prefix) and "/" not in r["path"][len(prefix):]]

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