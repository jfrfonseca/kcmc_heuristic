

// STDLib dependencies
#include <vector>     // vector
#include <csignal>    // SIGINT and other signals
#include <queue>      // queue
#include <iostream>   // cin, cout, endl
#include <sstream>    // ostringstream
#include <iomanip>    // setfill, setw
#include <algorithm>  // copy, fill, transform
#ifdef _WIN32
#include <windows.h>  // Windows thread CPU time
#else
#include <time.h>     // POSIX thread CPU time
#endif

// Dependencies from this package
#include "kcmc_instance.h"  // KCMC Instance class headers, exit_signal_handler

// ./heuristics 10 25 1 300 50 100 164708279 1 1
// ./heuristics 10 50 1 300 50 100 108645947 3 2
// ./heuristics 10 25 1 300 50 100 287194219 2 1


/* #####################################################################################################################
 * RUNTIME
 * */

#ifdef _WIN32
using ThreadCpuTime = unsigned long long;

inline ThreadCpuTime thread_cpu_time() {
    FILETIME creation, exit, kernel, user;
    if (!GetThreadTimes(
        GetCurrentThread(),
        &creation,
        &exit,
        &kernel,
        &user
    )) {
        return 0;
    }

    ULARGE_INTEGER kernel_time, user_time;
    kernel_time.LowPart = kernel.dwLowDateTime;
    kernel_time.HighPart = kernel.dwHighDateTime;
    user_time.LowPart = user.dwLowDateTime;
    user_time.HighPart = user.dwHighDateTime;
    return kernel_time.QuadPart + user_time.QuadPart;
}

inline long thread_cpu_elapsed_microseconds(ThreadCpuTime start, ThreadCpuTime end) {
    return end >= start ? static_cast<long>((end - start) / 10) : 0;
}
#else
using ThreadCpuTime = timespec;

inline ThreadCpuTime thread_cpu_time() {
    ThreadCpuTime time;
    if (clock_gettime(CLOCK_THREAD_CPUTIME_ID, &time) != 0) {
        time.tv_sec = 0;
        time.tv_nsec = 0;
    }
    return time;
}

inline long thread_cpu_elapsed_microseconds(ThreadCpuTime start, ThreadCpuTime end) {
    long long elapsed_seconds = static_cast<long long>(end.tv_sec) - start.tv_sec;
    long long elapsed_nanoseconds = static_cast<long long>(end.tv_nsec) - start.tv_nsec;
    if (elapsed_nanoseconds < 0) {
        elapsed_seconds -= 1;
        elapsed_nanoseconds += 1000000000LL;
    }
    if (elapsed_seconds < 0) {
        return 0;
    }
    return static_cast<long>(
        elapsed_seconds * 1000000LL + elapsed_nanoseconds / 1000LL
    );
}
#endif


void printout_short(
    const bool should_raise,
    KCMC_Instance *instance,
    const int kcmc_k,
    const int kcmc_m,
    const std::string name_of_applied_heuristic,
    const long duration,
    const int qt_sensors_for_connectivity,
    std::unordered_set<int> &heuristic_solution
) {
    // Prepare the output buffer
    std::ostringstream out;
    std::vector<int> used_sensors;

    // Sort the used sensors in the solution
    used_sensors.resize((int)heuristic_solution.size());
    std::copy(heuristic_solution.begin(), heuristic_solution.end(), used_sensors.begin());
    std::sort(used_sensors.begin(), used_sensors.end());

    // Print a line with:
    // If the instance is valid or not
    // - The key of the instance
    // - The name of the current operation
    // - The amount of microsseconds the method needed to run
    // - The number of used installation spots
    // - The number of used installation spots used directly for M-connectivity, and not those added exclusively for K-coverage
    // - The resulting map of the instance, as a binary of num_sensors bits
    out << instance->key() << "\t"
        << kcmc_k << "\t" << kcmc_m
        << "\t" << name_of_applied_heuristic
        << "\t" << duration
        << "\t" << heuristic_solution.size()
        << "\t" << qt_sensors_for_connectivity
        << "\t";
    for (const int i : used_sensors) {out << " " << i;}
    out << "\t";
    // Flush up to this point
    std::cout << out.str();

    // Re-Validate the instance
    std::unordered_set<int> solution_inactive_sensors;
    for (int sensor=0; sensor < instance->num_sensors; sensor++) {
        if (!isin(heuristic_solution, sensor)) {
            solution_inactive_sensors.insert(sensor);
        }
    }
    bool is_valid = instance->validate(should_raise, kcmc_k, kcmc_m, solution_inactive_sensors, false);
    std::cout << (is_valid ? "VALID" : "INVALID") << std::endl;
}


 void help(int argc, char* const argv[]) {
    std::cout << "RECEIVED LINE (" << argc << "): ";
    for (int i=0; i<argc; i++) {std::cout << argv[i] << " ";}
    std::cout << std::endl;
    std::cout << "Please, use the correct input for the KCMC instance heuristic optimizer:" << std::endl << std::endl;
    std::cout << "./optimizer <p> <s> <k> <area_s> <cov_v> <com_r> <seed> <kcmc_k> <kcmc_m> <s>*" << std::endl;
    std::cout << "  where:" << std::endl << std::endl;
    std::cout << "p > 0 is the number of POIs to be randomly generated" << std::endl;
    std::cout << "  if p is in one of the special cases, the corresponding instance will be used and all further parameters will be ignored" << std::endl;
    std::cout << "  if p=0, the 'Sao Paulo' instance will be used: 'KCMC;1 6 1;10 4 6;0;PS;0 0;0 2;SS;0 1;0 4;2 3;4 5;3 1;SK;1 0;5 0;' for K=2 M=1" << std::endl;
    std::cout << "s > 0 is the number of Sensors to be generated" << std::endl;
    std::cout << "k > 0 is the number of Sinks to be generated. If n=1, the sink will be placed at the center of the area" << std::endl;
    std::cout << "area > 0.0 is the int length of the square area where features will be placed" << std::endl;
    std::cout << "cov_r > 0.0 is the int radius around a Sensor where it can cover POIs" << std::endl;
    std::cout << "com_r > 0.0 is the int radius around a Sensor where it can communicate with other Sensors or Sinks" << std::endl << std::endl;
    std::cout << "seed is an integer number that is used as seed of the PRNG." << std::endl;
    std::cout << "kcmc_k > 0 is the K parameter for the KCMC problem" << std::endl;
    std::cout << "kcmc_m > 0 is the M parameter for the KCMC problem" << std::endl;
    std::cout << "s* is an optional list of inactive sensors (by their indices)" << std::endl;
    exit(0);
}


int main(int argc, char* const argv[]) {
    if ((argc < 10) && !(argc == 2 && atoi(argv[1]) == 0)) { help(argc, argv); }

    // Registers the signal handlers
    signal(SIGINT, exit_signal_handler);
    signal(SIGABRT, exit_signal_handler);
    signal(SIGTERM, exit_signal_handler);

    // The signals below are undefined in windows, exist only in linux
#ifndef _WIN32
    signal(SIGALRM, exit_signal_handler);
    signal(SIGSTOP, exit_signal_handler);
    signal(SIGKILL, exit_signal_handler);
#endif

    // Buffers
    int p, s, k, area_s, cov_v, com_r, kcmc_k, kcmc_m, arg_index, qt_sensors_for_connectivity;
    long long seed;
    bool should_raise = false;
    std::unordered_set<int> inactive_sensors, solution, solution_inactive_sensors;
    KCMC_Instance* instance = nullptr;

    // Prepare the thread CPU clock buffers
    ThreadCpuTime start = thread_cpu_time();
    ThreadCpuTime end = start;
    long duration = 0;

    p = atoi(argv[1]);
    if (p == 0) {
        printf("Using the 'Sao Paulo' instance for K=2 M=1\n");
        kcmc_k = 2;
        kcmc_m = 1;
        instance = new KCMC_Instance("KCMC;1 6 1;10 4 6;0;PS;0 0;0 2;SS;0 1;0 4;2 3;4 5;1 3;SK;1 0;5 0;");

    } else {
        if (p < 0) {
            p = -1*p;
            should_raise = true;
        }
        s = atoi(argv[2]);
        k = atoi(argv[3]);
        if (p <= 0 || s <= 0 || k <= 0) {throw std::invalid_argument("Invalid Pois, Sensors or Sinks parameters.");}
        area_s = atoi(argv[4]);
        cov_v = atoi(argv[5]);
        com_r = atoi(argv[6]);
        if (area_s <= 0 || cov_v <= 0 || com_r <= 0) {throw std::invalid_argument("Invalid area, coverage or communication parameters.");}
        seed = atoll(argv[7]);
        kcmc_k = atoi(argv[8]);
        kcmc_m = atoi(argv[9]);
        if (kcmc_k <= 0 || kcmc_m <= 0 || s <= kcmc_k) {throw std::invalid_argument("Invalid KCMC_K or KCMC_M parameters.");}

        // Parse the inactive sensors
        if (argc > 9) {for (arg_index=10; arg_index<argc; arg_index++){inactive_sensors.insert(atoi(argv[arg_index]));}}

        // De-serialize the actual instance
        instance = new KCMC_Instance(
            p, s, k,
            area_s, cov_v, com_r,
            seed
        );
    }

    // Print the header
    //printf("IsValid\nInstance\tKCMC_K\tKCMC_M\tHeuristicMethod\tRuntime\tNumSensorsUsed\tUsedSensors\n");

    // GREEDY =====================================================================================
    // Run the three GREEDY heuristics and validate the results before printing out.

    // GREEDY DKOV
    solution.clear();
    start = thread_cpu_time();
    qt_sensors_for_connectivity = instance->greedy_dkov(kcmc_k, kcmc_m, inactive_sensors, solution);
    end = thread_cpu_time();
    duration = thread_cpu_elapsed_microseconds(start, end);
    printout_short(should_raise, instance, kcmc_k, kcmc_m, "greedy_dkov", duration, qt_sensors_for_connectivity, solution);

    // GREEDY REUSE
    solution.clear();
    start = thread_cpu_time();
    qt_sensors_for_connectivity = instance->greedy_reuse(kcmc_k, kcmc_m, inactive_sensors, solution);
    end = thread_cpu_time();
    duration = thread_cpu_elapsed_microseconds(start, end);
    printout_short(should_raise, instance, kcmc_k, kcmc_m, "greedy_reuse", duration, qt_sensors_for_connectivity, solution);

    // GREEDY BREADTH
    solution.clear();
    start = thread_cpu_time();
    qt_sensors_for_connectivity = instance->greedy_breadth(kcmc_k, kcmc_m, inactive_sensors, solution);
    end = thread_cpu_time();
    duration = thread_cpu_elapsed_microseconds(start, end);
    printout_short(should_raise, instance, kcmc_k, kcmc_m, "greedy_breadth", duration, qt_sensors_for_connectivity, solution);

    // DINITZ =====================================================================================

    // DINITZ DKOV
    solution.clear();
    start = thread_cpu_time();
    qt_sensors_for_connectivity = instance->dinitz_dkov(kcmc_k, kcmc_m, inactive_sensors, solution);
    end = thread_cpu_time();
    duration = thread_cpu_elapsed_microseconds(start, end);
    printout_short(should_raise, instance, kcmc_k, kcmc_m, "dinitz_dkov", duration, qt_sensors_for_connectivity, solution);

    // DINITZ REUSE
    solution.clear();
    start = thread_cpu_time();
    qt_sensors_for_connectivity = instance->dinitz_reuse(kcmc_k, kcmc_m, inactive_sensors, solution);
    end = thread_cpu_time();
    duration = thread_cpu_elapsed_microseconds(start, end);
    printout_short(should_raise, instance, kcmc_k, kcmc_m, "dinitz_reuse", duration, qt_sensors_for_connectivity, solution);

    // DINITZ BREADTH
    solution.clear();
    start = thread_cpu_time();
    qt_sensors_for_connectivity = instance->dinitz_breadth(kcmc_k, kcmc_m, inactive_sensors, solution);
    end = thread_cpu_time();
    duration = thread_cpu_elapsed_microseconds(start, end);
    printout_short(should_raise, instance, kcmc_k, kcmc_m, "dinitz_breadth", duration, qt_sensors_for_connectivity, solution);

    return 0;
}
