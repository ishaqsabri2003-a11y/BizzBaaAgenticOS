from database.database import DatabaseManager
from security.authentication import AuthService
from os_engine.algorithms import OSSimulationEngine, SimProcess, VirtualFileSystem


def test_cpu_scheduling():
    procs = [SimProcess(1, "P1", 0, 5), SimProcess(2, "P2", 1, 3)]
    res = OSSimulationEngine.schedule_cpu(procs, "FCFS")
    assert res["avg_wt"] == 2.0
    assert res["avg_tat"] == 6.0


def test_bankers_algorithm():
    safe, seq = OSSimulationEngine.bankers_safety(
        available=[3, 3, 2],
        max_need=[[7, 5, 3], [3, 2, 2], [9, 0, 2], [2, 2, 2], [4, 3, 3]],
        allocated=[[0, 1, 0], [2, 0, 0], [3, 0, 2], [2, 1, 1], [0, 0, 2]],
    )
    assert safe is True
    assert seq == [1, 3, 4, 0, 2]


def test_auth_and_vfs(tmp_path):
    db = DatabaseManager(str(tmp_path / "test.db"))
    auth = AuthService(db)
    ok, _ = auth.login("admin", "admin")
    assert ok is True

    vfs = VirtualFileSystem(db)
    assert vfs.create_node("/home/Documents/notes.txt", False, "admin", "Hello")
    files = vfs.list_dir("/home/Documents")
    assert any(f["name"] == "notes.txt" for f in files)