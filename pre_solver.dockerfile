# Install CMAKE, GNU PARALLEL, STD++6 & CLEANUP
# USING DEBIAN 13.7 "Trixie" OS
FROM gcc:16.2-trixie

# INSTALL DEPS & CLEANUP
RUN apt -y update \
 && apt install -y cmake parallel \
 && apt -y autoremove && rm -rf /var/lib/apt/lists/*

# Work directory configurations
WORKDIR '/app'
