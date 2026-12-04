"""
Gurobi Optimizer Driver Script

python src/gurobi_optimizer.py
"""


# STDLib
import os
import json
import random
from datetime import datetime

# Google packages
from google.cloud.storage import Client as StorageClient
from google.api_core.exceptions import PreconditionFailed

# Payload packages
from kcmc_instance import KCMC_Instance
from gurobi_models import gurobi_kcmcut, gurobi_multi_flow, gurobi_single_flow

# Check if we are in the dev environment
IS_WINDOWS = os.name == 'nt'

# Place your own license file in here to develop locally
GUROBI_LICENSE_FILE = 'kcmc_ze_2026.gurobi.lic'

# If the same resutls should be reprocessed, set this to True. If False, the script will skip instances that already have results.
REDO = False

# LOCK configuration
LOCK_BUCKET = 'kcmc-2026'
LOCK_DIR = 'locks'


def acquire_lock(storage_client:StorageClient, bucket:str, filename:str, content:dict) -> bool:

    # Prepare the lock
    generation = random.randint(1, (2**32)-1)
    blob = storage_client.get_bucket(bucket).blob(filename, generation=generation)

    # Try to create/acquire the lock file, ONLY IF IT DOES NOT EXISTS (OPTIMISTIC LOCK)
    try:
        blob.upload_from_string(json.dumps(content), content_type='application/json', if_generation_match=0)
        return True  # Here, we are the first to acquire this lock!
    except PreconditionFailed:
        # Here, this lock already exists. Give up
        return False


def process_instance(
    instance_key:str,
    pre_heuristic:str,
    gurobi_model:str,
    time_limit:int,
    threads:int,
    data_dir:str,
    results_dir:str,
    logs_dir:str
) -> None:
    """
    Process a single instance of the KCMC problem using Gurobi.
    """

    # PARSING OF PARAMETERS -----------------------------------------------------------------------

    # Load the constants from the instance key
    (pois, sensors, sinks,
     area_side, covg_r, comm_r,
     random_seed
    ) = map(int, instance_key.strip().replace('KCMC;', '').replace(';END', '').replace(';', ' ').strip().split(' '))

    # Check the pre heuristic and the model
    gurobi_model_factory = {
        'kcmcut': gurobi_kcmcut,
        'multi_flow': gurobi_multi_flow,
        'single_flow': gurobi_single_flow
    }[gurobi_model]

    # Check the data dir
    assert os.path.exists(data_dir)

    # Prepare the OutputFile
    output_file = os.path.join(results_dir, '.'.join([
        instance_key.strip().replace(' ', '_'),
        pre_heuristic, gurobi_model,
        'json'
    ]))
    log_file = os.path.join(logs_dir, (output_file.rsplit('.json', 1)[0] + '.log').rsplit(os.sep, 1)[1])
    os.makedirs(os.path.dirname(output_file), exist_ok=True)
    os.makedirs(os.path.dirname(log_file), exist_ok=True)

    # Check if we have the results of this instance.
    if os.path.exists(output_file) and (not REDO):
        try:
            with open(output_file, 'r') as fin:
                results = json.load(fin)
            if len(results.get('parsed_solution', [])) > 0:
                return  # Here the data is good! We can skip this instance
        except Exception: pass  # Failure to load the file, we must try again

    # DE-SERIALIZE --------------------------------------------------------------------------------

    # De-Serialize the instance. The KCMC_K and KCMC_M are already in the instance
    kcmc_instance = KCMC_Instance(
        num_pois=pois,
        num_sensors=sensors,
        num_sinks=sinks,
        area_side=area_side,
        sensor_coverage_radius=covg_r,
        sensor_communication_radius=comm_r,
        random_seed=random_seed,
        data_dir=data_dir
    )
    assert pre_heuristic in kcmc_instance.pre_heuristic_results, f'UNKNOWN PRE-HEURISTIC {pre_heuristic}'

    # PREPARE MODEL -------------------------------------------------------------------------------

    # Build the model and its variables
    model = gurobi_model_factory(
        kcmc_instance,
        pre_heuristic,
        time_limit=int(time_limit),
        threads=threads,
        LOGFILE=log_file
    )

    # OPTIMIZE ------------------------------------------------------------------------------------

    # Run the model
    results = model.optimize(compress_variables=True)

    # STORE RESULTS AND EXIT ----------------------------------------------------------------------

    # Store the output
    with open(output_file, 'w') as fout:
        json.dump(results, fout, indent=2)



if __name__ == '__main__':
    if IS_WINDOWS:
        os.environ['GRB_LICENSE_FILE'] = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', GUROBI_LICENSE_FILE))  # Windows

    # GET PARAMETERS ------------------------------------------------------------------------------

    # Constants
    time_limit = 3600
    threads = 1

    # Data directory
    data_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'data')) if IS_WINDOWS else '/data'

    # Results directory
    if IS_WINDOWS:
        results_dir = os.path.join(data_dir, 'gurobi_optimizer_results')
        logs_dir = os.path.join(data_dir, 'gurobi_optimizer_logs')
    else:
        results_dir = '/results'
        logs_dir = '/tmp/kcmc_heuristic/logs/gurobi_optimizer'

    # Ensure directories
    os.makedirs(results_dir, exist_ok=True)
    os.makedirs(logs_dir, exist_ok=True)

    # Instances
    instance_keys = []
    with open(os.path.join(data_dir, 'instances.csv'), 'r') as fin:
        for line in fin:
            if line.startswith('#'): continue
            instance_keys.append(line.strip().split('|', 1)[0].strip())

    # Heuristic options
    pre_heuristic_options = [
        # 'greedy_dkov', 'greedy_reuse', 'greedy_breadth',
        'dinitz_dkov', 'dinitz_reuse', 'dinitz_breadth',
        'none'
    ]

    # Model options
    model_options = [
        'kcmcut',
        #'multi_flow',
        #'single_flow'
    ]

    # Format all the parameters
    parameters = [
        (instance_key, pre_heuristic, gurobi_model, time_limit, threads, data_dir, results_dir, logs_dir)
        for gurobi_model in model_options
        for instance_key in instance_keys
        for pre_heuristic in pre_heuristic_options
    ]
    if IS_WINDOWS:
        from tqdm import tqdm
        parameters = tqdm(parameters)  # TQDM only in development, not in production

    # List the attempts made
    storage_client = None
    attempts_made = set()
    attempts_file = os.path.join(logs_dir, 'attempts.txt')
    if IS_WINDOWS:
        if os.path.exists(attempts_file):
            with open(attempts_file, 'r') as fin:
                attempts_made = set([line.strip() for line in fin.readlines()])

    # In production, the attempts are retrieved from google cloud storage, each has a lock
    else:
        storage_client = StorageClient()

    # For each set of parameters
    for i, (instance_key, pre_heuristic, gurobi_model, time_limit, threads, data_dir, results_dir, logs_dir) in enumerate(parameters):

        # Ignore those already attempted
        if IS_WINDOWS:
            if f'{instance_key}|{pre_heuristic}|{gurobi_model}' in attempts_made:
                print(f'({os.environ.get("BATCH_TASK_INDEX", "-1")})[{i+1}/{len(parameters)}]  {datetime.now()}  SKIPPING {instance_key}|{pre_heuristic}|{gurobi_model} (ALREADY ATTEMPTED)')
                continue

            # If we got here, we should run. log the attempt
            with open(attempts_file, 'a') as fout:
                fout.write(f'{instance_key}|{pre_heuristic}|{gurobi_model}\n')

        # Running in production
        else:
            lock_content = {
                'lock_name': f"{LOCK_DIR}/{instance_key}.{pre_heuristic}.{gurobi_model}.json".replace(';', '_').replace(' ', '_'),
                'lock_time': str(datetime.now()),
                'lock_owner': str(os.environ.get('BATCH_TASK_INDEX', '-1'))
            }

            assert storage_client is not None
            if not acquire_lock(
                storage_client,
                LOCK_BUCKET,
                lock_content['lock_name'],
                lock_content
            ):
                print(f'({os.environ.get("BATCH_TASK_INDEX", "-1")})[{i+1}/{len(parameters)}]  {datetime.now()}  SKIPPING {instance_key}|{pre_heuristic}|{gurobi_model} (ALREADY HAS LOCK)')
                continue

            # If we got here, we should run and we have the lock

        # Perform the attempt
        print(f'({os.environ.get("BATCH_TASK_INDEX", "-1")})[{i+1}/{len(parameters)}]  {datetime.now()}  ATTEMPTING {instance_key}|{pre_heuristic}|{gurobi_model}')
        try:
            process_instance(
                instance_key=instance_key,
                    pre_heuristic=pre_heuristic,
                    gurobi_model=gurobi_model,
                    time_limit=time_limit,
                    threads=threads,
                    data_dir=data_dir,
                    results_dir=results_dir,
                    logs_dir=logs_dir
                )
        except Exception as exp:
            print(f'GOT AN EXEPTION! {exp}')
