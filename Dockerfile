# OpenSCAD Web Customizer — Docker Image
# Debian 12 (bookworm) base with OpenSCAD CLI + Python Flask

FROM debian:bookworm-slim

# Install OpenSCAD, Python, Mesa (software OpenGL for headless PNG rendering)
RUN apt-get update && apt-get install -y --no-install-recommends \
    openscad \
    python3 \
    python3-pip \
    xvfb \
    xauth \
    libgl1-mesa-dri \
    libgl1-mesa-glx \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install Python dependencies
COPY requirements.txt .
RUN pip3 install --break-system-packages --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Ensure output directories exist
RUN mkdir -p /app/output /app/preview

# OpenSCAD Web Customizer port
EXPOSE 8765

# Software rendering for headless PNG previews (Mesa LLVMpipe)
ENV LIBGL_ALWAYS_SOFTWARE=1

# Run Flask app
CMD ["python3", "app.py"]
