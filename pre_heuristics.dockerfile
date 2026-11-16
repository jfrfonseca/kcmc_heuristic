FROM gcc:16.2-trixie

WORKDIR /app

COPY ./builds/heuristics /app/heuristics
COPY ./data/instances.csv /app/instances.csv
COPY ./src/run_heuristics.sh /app/run_heuristics.sh

RUN chmod +x /app/run_heuristics.sh /app/heuristics

ENTRYPOINT ["/app/run_heuristics.sh"]
