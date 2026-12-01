# syntax=docker/dockerfile:1
FROM nvcr.io/nvidia/pytorch:26.06-py3

ENV CUDA_HOME=/usr/local/cuda \
    TORCH_CUDA_ARCH_LIST=8.7 \
    MAX_JOBS=2 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/workspace/HyTrack:/workspace/HyTrack/RadarMOTR

# Snapshot NVIDIA's core packages.
RUN python -c "from importlib.metadata import version as v; print('\n'.join(f'{n}=={v(n)}' for n in ['numpy','scipy','pandas','pillow','torch','torchvision']))" \
    > /tmp/before.txt && cat /tmp/before.txt

# Install RadarMOTR dependencies and Jetson monitoring client.
RUN python -m pip install --no-cache-dir \
        opencv-python-headless==4.10.0.84 \
        filterpy==1.4.5 \
        sacred==0.8.5 \
        joblib==1.3.2 \
        scikit-image==0.25.2 \
        jetson-stats==7.2.2

# Copy the complete research repository.
WORKDIR /workspace/HyTrack
COPY . .

# Install the research package.
RUN python -m pip install --no-cache-dir --no-deps -e .

# Work from the RadarMOTR submodule for its build and evaluation commands.
WORKDIR /workspace/HyTrack/RadarMOTR

# Patch the CUDA extension build condition.
RUN python - <<'PY'
from pathlib import Path

p = Path("models/ops/setup.py")
s = p.read_text()

old = "if torch.cuda.is_available() and CUDA_HOME is not None:"
new = "if CUDA_HOME is not None:"

if s.count(old) != 1:
    raise RuntimeError("Expected CUDA build condition not found exactly once.")

p.write_text(s.replace(old, new, 1))
PY

# Compile RadarMOTR's custom CUDA operator.
RUN cd models/ops && bash make.sh

# Verify NVIDIA's core packages remain unchanged after installation and build.
RUN python -c "from importlib.metadata import version as v; print('\n'.join(f'{n}=={v(n)}' for n in ['numpy','scipy','pandas','pillow','torch','torchvision']))" \
    > /tmp/after-build.txt && diff /tmp/before.txt /tmp/after-build.txt

# Verify required packages and project imports.
RUN python -c "import torch, torchvision, numpy, scipy, pandas, PIL, yaml, pycocotools, cv2, filterpy, sacred, joblib, tqdm, tabulate, matplotlib, skimage, pynvml, MultiScaleDeformableAttention, research; from jtop import jtop; print('torch', torch.__version__, 'numpy', numpy.__version__, 'cuda', torch.version.cuda); print('All imports successful')"

CMD ["/bin/bash"]
