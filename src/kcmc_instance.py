"""
KCMC_Instance Object

Run from the current dir to test the KCMC_Instance class.
> python kcmc_instance.py ../data/instances.csv
"""

# STDLib
from collections import defaultdict
import os, json, sys
from typing import Optional

# PIP
import pandas as pd


class KCMC_Instance():

    def __init__(
        self,
        num_pois: int, num_sensors: int, num_sinks: int,
        area_side: int, sensor_coverage_radius: int, sensor_communication_radius: int,
        random_seed: int,
        data_dir='data',
        only_sensors:Optional[list[str]]=None
    ):
        if not data_dir.startswith(os.path.sep): data_dir = os.path.join(os.path.dirname(__file__), data_dir)
        if only_sensors is None: only_sensors = []

        # Parse the base attributes
        self.num_pois = int(num_pois)
        self.num_sensors_original = int(num_sensors)
        self.num_sensors = int(num_sensors) if (len(only_sensors) == 0) else len(only_sensors)
        self.num_sinks = int(num_sinks)
        self.area_side = int(area_side)
        self.sensor_coverage_radius = int(sensor_coverage_radius)
        self.sensor_communication_radius = int(sensor_communication_radius)
        self.random_seed = int(random_seed)
        self.data_dir = data_dir

        # Format complex attributes
        self.instance_key = f'{self.num_pois} {num_sensors} {self.num_sinks};{self.area_side} {self.sensor_coverage_radius} {self.sensor_communication_radius};{self.random_seed}'
        self.instance_group_key = f'{self.num_pois}_{num_sensors}_{self.num_sinks}_{self.area_side}_{self.sensor_coverage_radius}_{self.sensor_communication_radius}'
        self.cx2_file = next((f for f in os.listdir(os.path.join(data_dir, 'cx2')) if f.startswith(f'kcmc_instance_{self.instance_group_key}_{self.random_seed}')), None)
        if not self.cx2_file: raise FileNotFoundError(f"CX2 file not found for instance: {self.instance_key}")
        self.cx2_file = os.path.join(data_dir, 'cx2', self.cx2_file)

        # Read the heuristic results for the instance
        self.heuristics_results_file = os.path.join(data_dir, 'heuristics_results.tsv')
        df = pd.read_csv(self.heuristics_results_file, sep='\t')
        df = df[df['instance_key'] == self.instance_key].copy(deep=True)
        assert set(df['is_valid'].unique()) == {'VALID'}, f'INVALID HEURISTIC RESULTS {self.instance_key}\n{df.to_markdown()}'
        assert len(df[df['sol_size'].astype(int) >= df['mcon_sol_size'].astype(int)]) == len(df), f'INVALID MCON SOL SIZE {self.instance_key}\n{df.to_markdown()}'
        assert len(df) == 6, f'MISSING PRE HEURISTICS {len(df)} | {self.instance_key}'
        assert len(df['kcmc_k'].unique()) == 1, 'Invalid KCMC K'
        assert len(df['kcmc_m'].unique()) == 1, 'Invalid KCMC M'

        # Parse the pre-heuristic results
        self.kcmc_k = int(df.iloc[0]['kcmc_k'])
        self.kcmc_m = int(df.iloc[0]['kcmc_m'])
        self.pre_heuristic_results = {
            ph['pre_heuristic']: {
                'processing_time': int(ph['cpu_time']),
                'solution': [f's{int(s)}' for s in ph['solution'].split(' ') if len(s.strip()) > 0]
            }
            for _, ph in df.iterrows()
        }

        # Read the CX2 serialization of the instance
        with open(self.cx2_file, 'r') as f:
            self.cx2 = f.read()

        # Parse the nodes
        data = json.loads(self.cx2)
        nodes = {
            n['id']: {
                'type': n['v']['node_type'],
                'name': n['v']['name'],
                'id': n['id'],
                'x': float(n['x']),
                'y': float(n['y'])
            }
            for n in data[3]['nodes']
        }
        assert len(nodes) > 0, 'NO NODES FOUND'
        assert len(nodes) == self.num_pois + self.num_sensors_original + self.num_sinks, f'INCORRECT NUMBER OF NODES ({len(nodes)} != ({self.num_pois} + {self.num_sensors_original} + {self.num_sinks}))'
        assert all(n['type'] in ['POI', 'SENSOR', 'SINK'] for n in nodes.values()), 'INVALID NODE TYPES'
        assert all((('x' in n) and ('y' in n)) for n in nodes.values()), 'NODES MISSING COORDINATES'
        assert all(isinstance(n['x'], float) and isinstance(n['y'], float) for n in nodes.values()), 'NODE COORDINATES MUST BE FLOATS'
        assert all(((0 <= n['x'] <= self.area_side) and (0 <= n['y'] <= self.area_side)) for n in nodes.values()), 'NODE COORDINATES OUT OF RANGE'

        # Just map the nodes
        map_pois = {n['id']: n for n in nodes.values() if n['type'] == 'POI'}
        map_sensors = {n['id']: n for n in nodes.values() if n['type'] == 'SENSOR'}
        map_sinks = {n['id']: n for n in nodes.values() if n['type'] == 'SINK'}
        assert len(map_pois) == self.num_pois, 'INCORRECT NUMBER OF POIS'
        assert len(map_sensors) == self.num_sensors_original, 'INCORRECT NUMBER OF SENSORS'
        assert len(map_sinks) == self.num_sinks, 'INCORRECT NUMBER OF SINKS'

        self.pois:dict[str,str] = {p['name']: p_id for p_id, p in map_pois.items()}
        self.sensors:dict[str,str] = {s['name']: s_id for s_id, s in map_sensors.items() if ((len(only_sensors) == 0) or (s['name'] in only_sensors))}
        self.sinks:dict[str,str] = {k['name']: k_id for k_id, k in map_sinks.items()}

        # Add int the NONE "pre_heuristic"
        self.pre_heuristic_results['none'] = {'processing_time': 0, 'solution': sorted(self.sensors.keys())}

        # Parse the edges
        self.poi_sensor:dict[str,set[str]] = defaultdict(set)
        self.sensor_poi:dict[str,set[str]] = defaultdict(set)
        self.sensor_sensor:dict[str,set[str]] = defaultdict(set)
        self.sensor_sink:dict[str,set[str]] = defaultdict(set)
        self.sink_sensor:dict[str,set[str]] = defaultdict(set)
        for edge in data[4]['edges']:
            source = nodes[edge['s']]
            target = nodes[edge['t']]

            if source['type'] == 'POI':
                assert target['type'] == 'SENSOR', 'POI MUST CONNECT TO SENSOR'
                poi = map_pois[source['id']]['name']
                sensor = map_sensors[target['id']]['name']
                if sensor not in self.sensors: continue  # For supporting only_sensor filters
                self.poi_sensor[poi].add(sensor)
                self.sensor_poi[sensor].add(poi)

            elif source['type'] == 'SENSOR':
                assert target['type'] != 'POI', 'THERE MUST BE NO SENSOR-POI EDGES'
                sensor = map_sensors[source['id']]['name']
                if sensor not in self.sensors: continue  # For supporting only_sensor filters

                if target['type'] == 'SINK':
                    sink = map_sinks[target['id']]['name']
                    self.sensor_sink[sensor].add(sink)
                    self.sink_sensor[sink].add(sensor)

                elif target['type'] == 'SENSOR':
                    other_sensor = map_sensors[target['id']]['name']
                    if other_sensor not in self.sensors: continue  # For supporting only_sensor filters
                    self.sensor_sensor[sensor].add(other_sensor)
                    self.sensor_sensor[other_sensor].add(sensor)

                else: raise ValueError(f'INVALID EDGE FROM {source["type"]} TO {target["type"]}')

            else: raise ValueError(f'INVALID EDGE FROM {source["type"]} TO {target["type"]}')

        # Check if the instance has k-coverage AND M-CONNECTIVITY
        for ph in [''] + list(self.pre_heuristic_results.keys()):
            size = len(self.get_sensors_in_pre_heuristic_solution(pre_heuristic=ph))
            assert size > 0, f'INSTANCE ({self.instance_key}) HAS NO SENSORS IN PRE-HEURISTIC SOLUTION "{ph}"'
            #if not ph.startswith('greedy_'):
            #    failure_pois = self.check_k_coverage(pre_heuristic=ph)
            #    assert failure_pois == '', f'INSTANCE ({self.instance_key}) POIS ARE NOT K={self.kcmc_k}-COVERED IN PRE-HEURISTIC SOLUTION "{ph}={size}": {failure_pois}'
            #    failure_pois = self.check_m_connectivity(pre_heuristic=ph)
            #    assert failure_pois == '', f'INSTANCE ({self.instance_key}) POIS ARE NOT M={self.kcmc_m}-CONNECTED IN PRE-HEURISTIC SOLUTION "{ph}={size}": {failure_pois}'

        # Format the values that are used in the linear model
        self.poi_edges = sorted({(p,s) for p, sensors in self.poi_sensor.items() for s in sensors})
        self.sink_edges = sorted({(s,k) for s, sinks in self.sensor_sink.items() for k in sinks})
        self.sensor_edges = sorted({(s1,s2) for s1, sensors in self.sensor_sensor.items() for s2 in sensors})
        self.inverse_coverage_graph = {p:sorted(self.poi_sensor[p]) for p in sorted(self.poi_sensor.keys())}

    def get_sensors_in_pre_heuristic_solution(self, pre_heuristic='') -> set[str]:
        """
        Get the sensors in the pre-heuristic solution.
        """
        if pre_heuristic == '': return set(self.sensors.keys())
        return set(self.pre_heuristic_results[pre_heuristic]['solution'])

    def check_k_coverage(self, pre_heuristic='') -> str:
        """
        Check if the instance is k-covered by the sensors.
        """
        sensors_in_solution = self.get_sensors_in_pre_heuristic_solution(pre_heuristic)
        result = ''
        for p, sensors in sorted(self.poi_sensor.items()):
            qt = len(sensors & sensors_in_solution)
            if qt < self.kcmc_k:
                result += f'{p}={qt} '
        return result

    def check_m_connectivity(self, pre_heuristic='') -> str:
        """
        Check if the instance is m-connected at each poi.
        An M-connected instance has at least M node-disjoint paths from each POI to the sink.
        Use the DINITZ algorithm to find the maximum number of node-disjoint paths from each POI to the sink.
        """
        sensors_in_solution = self.get_sensors_in_pre_heuristic_solution(pre_heuristic)
        result = ''
        for p in sorted(self.pois.keys()):

            # Build the graph of sensors in the solution
            graph:dict[str,set[str]] = defaultdict(set)
            for i in sensors_in_solution:
                for j in self.sensor_sensor[i]:
                    if j in sensors_in_solution:
                        graph[i].add(j)
                        graph[j].add(i)
                for s in self.sensor_sink[i]:
                    graph[i].add(s)
                    graph[s].add(i)

            # Add the POI to the graph
            for s in self.poi_sensor[p]:
                if s in sensors_in_solution:
                    graph[p].add(s)
                    graph[s].add(p)

            # Add each sink to the graph, mapping each to the ultimate-sink "kk"
            for k, sensors_connecting_to_the_sink_k in self.sink_sensor.items():

                # Add m replicas of the sink to the graph, each connected to the sensors that connect to the sink k
                for m in range(self.kcmc_m):
                    sink_replica = f'{k}.{m}'
                    for s in sensors_connecting_to_the_sink_k:
                        if s in sensors_in_solution:
                            graph[sink_replica].add(s)
                            graph[s].add(sink_replica)

                    # Each replica connects to the ultimate-sink "kk"
                    graph[sink_replica].add('kk')
                    graph['kk'].add(sink_replica)

            # Use Dinitz algorithm to find the maximum number of node-disjoint paths from POI to the ultimate-sink "kk"
            max_flow = 0
            while True:

                # BFS to find an augmenting path
                parent:dict[str,str] = {p: ''}
                queue = [p]
                while queue:
                    u = queue.pop(0)
                    for v in graph[u]:
                        if v not in parent:
                            parent[v] = u
                            if v == 'kk':
                                break
                            queue.append(v)
                    else:
                        continue
                    break
                else:
                    break

                # Augment the flow along the path found
                v = 'kk'
                while v != p:
                    u = parent[v]
                    graph[u].remove(v)
                    graph[v].remove(u)
                    v = u

                max_flow += 1

                # Stop if we already reached the required m-connectivity
                if max_flow >= self.kcmc_m:
                    break

            # The flow must be at least m for the instance to be m-connected at the POI p
            if max_flow < self.kcmc_m:
                result += f'{p}={max_flow} '

        return result

    def reduce_to_pre_heuristic(self, pre_heuristic:str) -> 'KCMC_Instance':
        return KCMC_Instance(
            self.num_pois, self.num_sensors, self.num_sinks,
            self.area_side, self.sensor_coverage_radius, self.sensor_communication_radius,
            self.random_seed, self.data_dir,
            only_sensors=self.pre_heuristic_results[pre_heuristic]['solution']
        )


if __name__ == "__main__":
    instances_file = sys.argv[1]
    data_dir = os.path.dirname(os.path.abspath(instances_file))
    print(data_dir)
    print(instances_file)

    from tqdm import tqdm
    with open(instances_file, 'r') as f:
        for line in tqdm(f):
            (pois, sensors, sinks,
             area_side, covg_r, comm_r,
             random_seed
            ) = map(int, line.split(' | ')[0].replace('KCMC;', '').replace(';END', '').replace(';', ' ').strip().split(' '))

            # Test loading the instance
            kcmc = KCMC_Instance(
                num_pois=pois,
                num_sensors=sensors,
                num_sinks=sinks,
                area_side=area_side,
                sensor_coverage_radius=covg_r,
                sensor_communication_radius=comm_r,
                random_seed=random_seed,
                data_dir=data_dir
            )

    print('ALL OK')
