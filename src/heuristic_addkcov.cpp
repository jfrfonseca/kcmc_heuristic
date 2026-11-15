/** KCMC_INSTANCE_HANDLING.cpp
 * Implementation of non-payload services of the KCMC instance object headers
 * Jose F. R. Fonseca
 */


// STDLib dependencies
#include <iostream>   // cout, endl, cerr
#include <sstream>    // ostringstream
#include <random>     // mt19937, uniform_real_distribution
#include <queue>      // priority_queue
#include <algorithm>  // reverse

// Dependencies from this package
#include "kcmc_instance.h"  // KCMC Instance class headers


bool KCMC_Instance::find_shortest_path(std::vector<int> &shortest_path, const int sensor, const std::unordered_set<int> &solution, const std::unordered_set<int> &inactive_sensors) {

    // Buffers
    int a_sensor;
    std::unordered_map<int,int> predecessors;
    std::queue<int> queue;
    shortest_path.clear();
    queue.push(sensor);  // Start at the SENSOR
    if (isin(solution, sensor)) {throw std::runtime_error("Sensor in solution!");}

    // Start the predecessors
    predecessors[sensor] = -1;

    // While there is still sensors to explore
    // Get the sensor at the front of the queue and pop (remove) it from the queue
    while (!queue.empty()) {
        a_sensor = queue.front();
        queue.pop();

        // For every neighbor of the sensor that is not inactive nor already in the path
        for (const int neighbor_sensor : set_diff(set_diff(this->sensor_sensor[a_sensor], inactive_sensors), predecessors)) {

            // If the neighbor is in the solution, return the path we have from here from here
            if (isin(solution, neighbor_sensor)) {
                while (a_sensor != -1) {
                    shortest_path.push_back(a_sensor);
                    a_sensor = predecessors.at(a_sensor);
                }

                // Revert the path and return success
                std::reverse(shortest_path.begin(), shortest_path.end());
                return true;
            }

            // If the neighbor is not in the solution, add it to the queue and add its predecessor
            queue.push(neighbor_sensor);
            predecessors[neighbor_sensor] = a_sensor;
        }
    }

    // If we got here, return a flag that we could not find a path!
    return false;
}


/* #####################################################################################################################
 * AddKCov PROCEDURE - ADD K COVERAGE
 * Adds sensors to a M-Connectivity solution until we have K-Coverage
 * For every POI, checks those that are still missing coverage
 * For every POI that is missing coverage, check the sensors that cover it, that are not inactive nor in the solurion, and add them to a list of candidate sensors.
 * For each candidate sensor, use BFS to find the shortest path between the candidate sensor and any sensor in the solution
 *   - Some candidates might not have any path, because they should not be used for K-Coverage (disconnected satellite sensors).
 *   - For every sensor in the shortest path found
 *     - Add the POIs (that dont have enough coverage) that are covered by the sensor to the set of path-covered POIs
 *   - Add, to the first sensor in the path, a number of votes equal to the size of the set of path-covered POIs
 * Select the most voted path and add it to the solution
 * Loop again until no POIs need more coverage
 */

int KCMC_Instance::add_kcov(const int k, const std::unordered_set<int> &inactive_sensors, std::unordered_set<int> &solution) {

    // buffers
    bool valid;
    int poi, qt_added=0, most_voted_sensor, most_votes, shortest_path_length, path_length;
    std::vector<int> current_coverage, pois_missing_coverage, shortest_path;
    std::unordered_set<int> candidate_sensors, path_covered_pois;
    std::unordered_map<int, int> sensor_votes;  // Map from sensor to its quantity of votes
    std::unordered_map<int, std::vector<int>> sensor_paths;  // Map from sensor to its quantity of votes

    // Start a buffer counting, for each poi, how many of the sensors already in the solution cover it
    // Start a queue of POIs that still need coverage
    // Return early if no POIs are still in need of coverage
    current_coverage.clear();
    current_coverage.resize(this->num_pois);
    pois_missing_coverage.clear();
    for (poi = 0; poi < this->num_pois; ++poi) {
        current_coverage[poi] = (int)(set_intersection(this->poi_sensor[poi], solution).size());
        // Add to the queue if the POI doesnt have enough coverage
        if (current_coverage[poi] < k) {pois_missing_coverage.push_back(poi);}
    }
    if (pois_missing_coverage.empty()) {return 0;}

    // While there are still POIs in the queue that need coverage
    while (!pois_missing_coverage.empty()) {
        candidate_sensors.clear();
        sensor_votes.clear();
        sensor_paths.clear();

        // For each POI in the queue
        for (const int &poi : pois_missing_coverage) {

            // For each sensor that covers this POI, is not inactive nor is already in the solution
            for (const int &sensor : this->poi_sensor[poi]) {
                if (!isin(inactive_sensors, sensor) && !isin(solution, sensor)) {

                    // Add this sensor as a candidate
                    candidate_sensors.insert(sensor);
                }
            }
        }

        // For each candidate sensor
        for (const int &sensor : candidate_sensors) {
            path_covered_pois.clear();

            // Find the shortest path between this sensor and the current solution
            // The shortest path always includes the current sensor, always having size of at least one
            valid = this->find_shortest_path(shortest_path, sensor, solution, inactive_sensors);

            // If the result for this sensor is valid (i.e. there is a path from it to the solution)
            if (valid) {
                if (((int)shortest_path.size()) == 0) {throw std::runtime_error("Invalid path of length 0");}

                // For each sensor in the path (and it includes the first "main" sensor)
                for (const int sensor_in_path : shortest_path) {

                    // Add to the set of POIs covered by the path all the POIs covered by this sensor in the path
                    path_covered_pois = set_merge(
                        path_covered_pois,
                        set_intersection(pois_missing_coverage, this->sensor_poi[sensor_in_path])
                    );
                }

                // Set the number of votes for this sensor
                if (((int)path_covered_pois.size()) == 0) {throw std::runtime_error("Invalid number of votes");}
                sensor_votes[sensor] = (int)path_covered_pois.size();
                sensor_paths[sensor] = shortest_path;
            }
        }
        if (((int)sensor_votes.size()) == 0) {throw std::runtime_error("No valid sensor found to cover remaining POIs.");}

        // Compute the sensor with the most votes
        most_votes = 0;
        shortest_path_length = LARGE_NUMBER;
        for (const auto &sensor : sensor_votes) {
            path_length = (int)sensor_paths[sensor.first].size();

            // If the sensor has the most votes or has the same number of the champion in a shorter path
            if (
                  (sensor.second > most_votes)
                | ((sensor.second == most_votes) & (shortest_path_length > path_length))
            ) {
                most_voted_sensor = sensor.first;
                most_votes = sensor.second;
                shortest_path_length = path_length;
            }
        }

        // Add the most voted sensor (and its path) to the solution
        for (const int sensor : sensor_paths[most_voted_sensor]) {
            if (solution.insert(sensor).second) {
                qt_added += 1;
            }
        }

        // Update the coverage - the whole coverage, since the sensor might cover many pois
        // And maybe even its path might cover other POIs
        current_coverage.clear();
        current_coverage.resize(this->num_pois);
        pois_missing_coverage.clear();
        for (poi = 0; poi < this->num_pois; ++poi) {
            current_coverage[poi] = (int)(set_intersection(this->poi_sensor[poi], solution).size());

            // Add to the queue if the POI doesnt have enough coverage
            if (current_coverage[poi] < k) {pois_missing_coverage.push_back(poi);}
        }
        if (pois_missing_coverage.empty()) {return qt_added;}
    }

    return qt_added;  // Return the number of sensors added
}
