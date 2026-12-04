"""
GUROBI Single-Flow and Multi-Flow ILP Model Objects Factory
"""


from typing import Any

import gurobipy as gp
from gurobipy import GRB

from kcmc_instance import KCMC_Instance
from gurobi_model_wrapper import GurobiModelWrapper


"""
# ######################################################################################################################
# KCMCut - GUARANTEES A PATH BETWEEN EACH POI-COVERING SENSOR AND THE SINK!!
"""


def gurobi_kcmcut(
    full_kcmc_instance:KCMC_Instance,
    pre_heuristic:str,
    time_limit=60, threads=1, LOGFILE=None
) -> GurobiModelWrapper:

    # Prepare the model object, using the wrapper
    # Already reduces the instance to the pre-heuristic version of the instance
    # All instances are single-sink or converted to single-sink, so we can assume that the sink is unique
    model_mf = GurobiModelWrapper(
        'kcmcut', full_kcmc_instance.kcmc_k, full_kcmc_instance.kcmc_m,
        full_kcmc_instance, pre_heuristic,
        time_limit, threads, LOGFILE
    )
    assert len(model_mf.kcmc_instance.sinks.keys()) == 1, 'THIS VERSION ONLY SUPPORTS SINGLE-SINK!'
    #print(f'K={full_kcmc_instance.kcmc_k} ; M={full_kcmc_instance.kcmc_m}; POIS={len(full_kcmc_instance.pois)}; SENSORS={len(full_kcmc_instance.sensors)}')

    # P is the set of all POIs in the instance (no pre-heuristic removes POIs)
    # MEMSPACE = |P|= |POIs|
    P = sorted(model_mf.kcmc_instance.pois.keys())
    #print(f'POIS={len(P)}, {P}')

    # s_0 is the unique sink in the instance (no pre-heuristic removes sinks)
    # MEMSPACE = 1
    s_0 = sorted(model_mf.kcmc_instance.sinks.keys())[0]
    #print(f'SINK={s_0}')

    # V is the set of vertices (POIs and sensors and the sink, that counts as a sensor)
    # V^i is the set of all sensors in the instance (after removing those ignored by the pre-heuristic), the sink included
    # V^p is the set of all POIs in the instance
    # MEMSPACE = |V^i| + |V^p| = |sensors| + 1 + |POIs|
    V_i = sorted(model_mf.kcmc_instance.sensors.keys()) + [s_0]
    #print(f'SENSORS_AND_SINK={len(V_i)}, {V_i}')
    V_p = P

    # A is the set of all edges in the instance (after removing those ignored by the pre-heuristic).
    #     Edges are directed, none ends at a POI nor starts at the sink.
    #     Edges are directed from POIs to sensors, from sensors to sensors, and from sensors to the sink.
    # A^k is the set of all edges in the instance that leave a POI and a sensor that can cover it (after removing those ignored by the pre-heuristic)
    # A^m is the set of all edges in the instance that are incident to two sensors that can communicate to each other (after removing those ignored by the pre-heuristic)
    # MEMSPACE = |A^k| + |A^m| + |A^s| = |POI edges| + |sensor edges| + |sink edges|
    A_k = model_mf.kcmc_instance.poi_edges
    A_m = model_mf.kcmc_instance.sensor_edges
    A_s = model_mf.kcmc_instance.sink_edges
    A = sorted(A_k)+sorted(A_m)+sorted(A_s)
    #print('\n'.join([f'{i}: {a}' for i, a in enumerate(A)]))
    set_A = set(A)

    # Decision variable x \in V^i
    # x is 1 if the sensor is selected in the output, 0 otherwise
    # MEMSPACE = |V^i| = |sensors| + 1
    X = model_mf.add_vars(V_i, name='x', vtype=GRB.BINARY)

    # Auxiliary variable Z guarantees that there are K sensors covering each POI, and that there is a path from each of those sensors to the sink (might not be disjoint paths)
    # Z is a flow variable that represents an edge in A being used to support POI p in its need for coverage.
    # Z is 1 if the edge is used in the flow from a POI to the sink, 0 otherwise
    # MEMSPACE = |P| * |A| = |POIs| * (|POI edges| + |sensor edges| + |sink edges|)
    Z = model_mf.add_vars([(p,i,j) for p in V_p for i,j in A], name='z', vtype=GRB.BINARY)

    # Auxiliary variable Y guarantees that there are M sensors that cover each POI, and that there is a SENSOR-DISJOINT path from each of those sensors to the sink
    # Y is a flow variable that represents an edge in A being used to support POI p in its need for communication.
    # Y is 1 if the edge is used in the flow from a POI to the sink, 0 otherwise
    # MEMSPACE = |P| * |A| =  |POIs| * (|POI edges| + |sensor edges| + |sink edges|)
    Y = model_mf.add_vars([(p,i,j) for p in V_p for i,j in A], name='y', vtype=GRB.BINARY)

    # Set the objective function - minimize the sum of X
    model_mf.set_objective(X.sum('*'), GRB.MINIMIZE)

    # Set the CONSTRAINTS -------------------------------------------------------------------------

    # I) Flow in the Z varables must be +k when leaving a POI, -k when arriving at the sink, and 0 otherwise
    for p in V_p:
        for i in V_i + [p]:
            model_mf.add_constraints(
                # LEFT SIDE: sum of flows leaving node i for POI p
                gp.quicksum(Z.select(p, i, '*'))
                # MINUS
                -
                # RIGHT SIDE: sum of flows arriving at node i for POI p
                gp.quicksum(Z.select(p, '*', i))
                ## EQUALS
                ==
                # K if i is the POI p, -K if i is the sink s_0, and 0 otherwise
                {
                    p: model_mf.kcmc_instance.kcmc_k,
                    s_0: -model_mf.kcmc_instance.kcmc_k
                }.get(i, 0),
                name=f"flow_k_z__{p}_{i}"
            )

    # II) Projection of Z and X: if a sensor is not selected, it cannot be used in the flow for any POI
    for p in V_p:
        for i in V_i:
            model_mf.add_constraints(
                gp.quicksum(Z.select(p, i, '*')) <= X.prod({i: model_mf.kcmc_instance.kcmc_k}, i),  # Should be a single value times K
                name=f"projection_zx__{p}_{i}_x_{i}"
            )

    # III) Flow in the Y varables must be +m when leaving a POI, -m when arriving at the sink, and 0 otherwise
    for p in V_p:
        for i in V_i + [p]:
            model_mf.add_constraints(
                # LEFT SIDE: sum of flows leaving node i for POI p
                gp.quicksum(Y.select(p, i, '*'))
                # MINUS
                -
                # RIGHT SIDE: sum of flows arriving at node i for POI p
                gp.quicksum(Y.select(p, '*', i))
                ## EQUALS
                ==
                # M if i is the POI p, -M if i is the sink s_0, and 0 otherwise
                {
                    p: model_mf.kcmc_instance.kcmc_m,
                    s_0: -model_mf.kcmc_instance.kcmc_m
                }.get(i, 0),
                name=f"flow_m_y__{p}_{i}"
            )

    # IV) Projection of Y and X: if a sensor is not selected, it cannot be used in the flow for any POI
    for p in V_p:
        for i in V_i:
            model_mf.add_constraints(
                gp.quicksum(Y.select(p, i, '*')) <= X.sum(i),  # Should be a single value
                name=f"projection_yx__{p}_{i}_x_{i}"
            )

    # Return the model
    return model_mf


"""
# ######################################################################################################################
# MULTI-FLOW - DOES NOT GUARANTEE A PATH BETWEEN EACH POI-COVERING SENSOR AND THE SINK
"""


def gurobi_multi_flow(
    full_kcmc_instance:KCMC_Instance,
    pre_heuristic:str,
    time_limit=60, threads=1, LOGFILE=None,
    y_binary=True
) -> GurobiModelWrapper:

    # Prepare the model object, using the wrapper
    model_mf = GurobiModelWrapper(
        'multi_flow', full_kcmc_instance.kcmc_k, full_kcmc_instance.kcmc_m,
        full_kcmc_instance, pre_heuristic,
        time_limit, threads, LOGFILE
    )

    # Extract the component sets
    P = sorted(model_mf.kcmc_instance.pois.keys())
    I = sorted(model_mf.kcmc_instance.sensors.keys())
    s = sorted(model_mf.kcmc_instance.sinks.keys())
    assert len(s) == 1, 'THIS VERSION ONLY SUPPORTS SINGLE-SINK!'

    A_c = model_mf.kcmc_instance.poi_edges
    A_s = model_mf.kcmc_instance.sink_edges
    A_g = model_mf.kcmc_instance.sensor_edges
    A = A_c + A_g + A_s

    iC = model_mf.kcmc_instance.inverse_coverage_graph
    L = [str(m) for m in range(model_mf.kcmc_instance.kcmc_m)]

    # Set the variables
    X = model_mf.add_vars(I, L, name='x', vtype=GRB.BINARY)
    if y_binary:
        Y = model_mf.add_vars(A, P, L, name='y', vtype=GRB.BINARY)
    else:
        Y = model_mf.add_vars(A, P, L, name='y')

    # Set the objective function
    model_mf.set_objective(X.sum('*', '*'), GRB.MINIMIZE)

    # Set the CONSTRAINTS -------------------------------------------------------------------------

    # Disjunction -----------------------------------------
    disjunction = model_mf.add_constraints(
        (X.sum(i, '*') <= 1
         for i in I),
        name="disjunction"
    )

    # Flow ------------------------------------------------
    flow_p = model_mf.add_constraints(
        ((  gp.quicksum(Y.select(p, '*', p, l))
          - gp.quicksum(Y.select('*', p, p, l))) == 1
         for p in P
         for l in L),
        name="flow_p"
    )

    flow_i = model_mf.add_constraints(
        ((  gp.quicksum(Y.select(i, '*', p, l))
          - gp.quicksum(Y.select('*', i, p, l))) == 0
         for i in I
         for p in P
         for l in L),
        name="flow_i"
    )

    flow_s = model_mf.add_constraints(
        ((  gp.quicksum(Y.select(s, '*', p, l))
          - gp.quicksum(Y.select('*', s, p, l))) == -1
         for p in P
         for l in L),
        name="flow_s"
    )

    # Projection ------------------------------------------
    projection = model_mf.add_constraints(
        (Y.sum(i, '*', p, l) <= X.sum(i, l)
         for i in I
         for p in P
         for l in L),
        name="projection"
    )

    # K-Coverage ------------------------------------------
    k_coverage = model_mf.add_constraints(
        (gp.quicksum(X.select(sorted(iC[p]), '*')) >= model_mf.kcmc_instance.kcmc_k
         for p in P),
        name="k_coverage"
    )

    # Return the model
    return model_mf


"""
# ######################################################################################################################
# SINGLE-FLOW - DOES NOT GUARANTEE A PATH BETWEEN EACH POI-COVERING SENSOR AND THE SINK
"""


def gurobi_single_flow(
    full_kcmc_instance:KCMC_Instance,
    pre_heuristic:str,
    time_limit=60, threads=1, LOGFILE=None,
    y_binary=True
) -> GurobiModelWrapper:

    # Prepare the model object, using the wrapper
    model_sf = GurobiModelWrapper(
        'single_flow', full_kcmc_instance.kcmc_k, full_kcmc_instance.kcmc_m,
        full_kcmc_instance, pre_heuristic,
        time_limit, threads, LOGFILE
    )

    # Extract the component sets
    P = sorted(model_sf.kcmc_instance.pois.keys())
    I = sorted(model_sf.kcmc_instance.sensors.keys())
    s = sorted(model_sf.kcmc_instance.sinks.keys())
    assert len(s) == 1, 'THIS VERSION ONLY SUPPORTS SINGLE-SINK!'

    A_c = model_sf.kcmc_instance.poi_edges
    A_s = model_sf.kcmc_instance.sink_edges
    A_g = model_sf.kcmc_instance.sensor_edges
    A = A_c + A_g + A_s

    iC = model_sf.kcmc_instance.inverse_coverage_graph
    # L = [str(m) for m in range(kcmc_m)] not used in this formulation

    # Set the variables
    X = model_sf.add_vars(I, name='x', vtype=GRB.BINARY)
    if y_binary:
        Y = model_sf.add_vars(A, P, name='y', vtype=GRB.BINARY)
    else:
        Y = model_sf.add_vars(A, P, name='y')

    # Set the objective function
    model_sf.set_objective(X.sum('*'), GRB.MINIMIZE)

    # Set the CONSTRAINTS -------------------------------------------------------------------------

    # Flow ------------------------------------------------
    flow_p = model_sf.add_constraints(
        ((  gp.quicksum(Y.select(p, '*', p))
          - gp.quicksum(Y.select('*', p, p))) == model_sf.kcmc_instance.kcmc_m
         for p in P),
        name="flow_p"
    )

    flow_s = model_sf.add_constraints(
        ((  gp.quicksum(Y.select(s, '*', p))
          - gp.quicksum(Y.select('*', s, p))) == -1 * model_sf.kcmc_instance.kcmc_m
         for p in P),
        name="flow_s"
    )

    flow_i = model_sf.add_constraints(
        ((  gp.quicksum(Y.select(i, '*', p))
          - gp.quicksum(Y.select('*', i, p))) == 0
         for i in I
         for p in P),
        name="flow_i"
    )

    # Projection ------------------------------------------
    projection = model_sf.add_constraints(
        (Y.sum(i, '*', p) <= X.sum(i)
         for i in I
         for p in P),
        name="projection"
    )

    # K-Coverage ------------------------------------------
    k_coverage = model_sf.add_constraints(
        (gp.quicksum(X.select(sorted(iC[p]), '*')) >= model_sf.kcmc_instance.kcmc_k
         for p in P),
        name="k_coverage"
    )

    # Return the model
    return model_sf
