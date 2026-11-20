import os
import subprocess
import glob
import sys
import tempfile

REPO = os.path.dirname(os.path.abspath(__file__))
VAL = os.path.join(REPO, "VAL", "build", "bin", "Validate")
DATA = os.path.join(REPO, "Data")

def validate(domain, problem, plan_path):
    """Run VAL on a single plan. Returns (is_valid:bool, Full VAL printout)

    Args:
        domain (_type_): The domain of the problem.
        problem (_type_): The current problem.
        plan_path (_type_): The path to the plan to solve the problem.

    Returns:
        bool, str: Returns (is_valid:bool, Full VAL printout)
    """
    out = subprocess.run([VAL, "-v", domain, problem, plan_path],
                         capture_output=True, text=True).stdout
    #Check if Plan Valid is in the output, works with blocksworld but might not work on all of them.    
    return "Plan valid" in out, out

def validate_dataset(dataset_dir):
    """Check every gold plan in one AutoPlanBench dataset folder.

    Args:
        dataset_dir (_type_): A complete dataset folder in AutoPlanBench

    """
    domain = os.path.join(dataset_dir, "domain.pddl")
    if not os.path.exists(domain):
        raise FileNotFoundError(f"No domain.pddl in {dataset_dir}")
    
    results = {"passed":[], "failed": [], "skipped": []}
    
    gold_plans = sorted(glob.glob(os.path.join(dataset_dir, "adapted_gold_plans", "*.txt")))
    
    for plan_path in gold_plans:
        plan_name = os.path.basename(plan_path)
        problem_name = plan_name.replace("_gold_plan.txt", ".pddl")
        problem_path = os.path.join(dataset_dir, "adapted_instances", problem_name)
        
        if not os.path.exists(problem_path):
            results["skipped"].append(problem_name)
            continue
        
        ok, report = validate(domain, problem_path, plan_path)
        
        if ok:
            results["passed"].append(problem_name)
        else:
            results["failed"].append((problem_name), report)
        
    return results
    
def validate_plan_text(dataset_dir, problem_name, plan_text):
    """Validate a plan given as a string, parsed from model output.
    

    Args:
        dataset_dir (_type_): The dataset being used.
        problem_name (_type_): The problem being used.
        plan_text (_type_): the parsed model output.
    """
    domain = os.path.join(dataset_dir, "domain.pddl")
    problem = os.path.join(dataset_dir, "adapthed_instances", problem_name)
    
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
        f.write(plan_text)
        tmp = f.name
    try:
        return validate(domain, problem, tmp)
    finally:
        os.remove(tmp) 
    
def main():
    datasets = sys.argv[1:] or ["blocksworld"]
    for name in datasets:
        r = validate_dataset(os.path.join(DATA, name))
        for problem_name, report in r["failed"]:
            print(f"FAIL  {name}/{problem_name}\n{report}")
        for problem_name in r["skipped"]:
            print(f"SKIP  {name}/{problem_name}: no puzzle file")
        print(f"{name}: {len(r['passed'])} passed, {len(r['failed'])} failed, "
            f"{len(r['skipped'])} skipped\n") 


if __name__ == "__main__":
    main()
    
    