"""Run Python inside the running Unreal Editor via PythonScriptPlugin remote execution.
usage: python uerun.py script.py [args...]   |   python uerun.py -c "code"
"""
import sys, time
sys.path.insert(0, r"C:\Program Files\Epic Games\UE_5.8\Engine\Plugins\Experimental\PythonScriptPlugin\Content\Python")
import remote_execution as rex

def main():
    if sys.argv[1] == "-c":
        cmd, mode = sys.argv[2], rex.MODE_EXEC_FILE
    else:
        cmd, mode = " ".join('"%s"' % a if " " in a else a for a in sys.argv[1:]), rex.MODE_EXEC_FILE
    re = rex.RemoteExecution()
    re.start()
    t0 = time.time()
    while not re.remote_nodes and time.time() - t0 < 20:
        time.sleep(0.2)
    if not re.remote_nodes:
        print("NO_EDITOR: no Unreal Editor found on remote execution")
        re.stop(); sys.exit(2)
    re.open_command_connection(re.remote_nodes[0])
    res = re.run_command(cmd, unattended=True, exec_mode=mode)
    re.stop()
    for o in res.get("output", []):
        print(("[%s] " % o["type"] if o["type"] != "Info" else "") + o["output"].rstrip())
    if res.get("result") not in (None, "None", ""):
        print("RESULT:", res["result"])
    sys.exit(0 if res.get("success") else 1)

main()
