import sys
import xml.etree.ElementTree as ET
#cocotb export results as xml

def summarize(path):
    try:
        root = ET.parse(path).getroot()
    except (OSError, ET.ParseError) as exc:
        return 0, ["{}: no readable results ({})".format(path, exc)]
    passed, failed = 0, []
    for case in root.iter("testcase"):
        name = "{}.{}".format(case.get("classname", ""), case.get("name", ""))
        if case.find("failure") is not None or case.find("error") is not None:
            failed.append(name)
        elif case.find("skipped") is None:
            passed += 1
    if passed == 0 and not failed:
        failed.append("{}: contains no tests".format(path))
    return passed, failed

def main(paths):
    total_pass, total_fail = 0, []
    for path in paths:
        passed, failed = summarize(path)
        total_pass += passed
        total_fail += failed
    for name in total_fail:
        print("FAIL  " + name)
    print("{} passed, {} failed".format(total_pass, len(total_fail)))
    return 1 if total_fail else 0

if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit("usage: check_results.py results.xml [...]")
    sys.exit(main(sys.argv[1:]))
