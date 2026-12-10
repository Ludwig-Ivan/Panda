import modal

app = modal.App("panda-ia-vision")
modelos = modal.Volume.from_name("panda-modelos", create_if_missing=True)

image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("libgl1", "libglib2.0-0")
    .pip_install(
        "torch==2.6.0",
        "torchvision==0.21.0",
        index_url="https://download.pytorch.org/whl/cu124",
    )
    .pip_install_from_requirements("ia-service/requirements/base.txt")
    .pip_install("transformers==5.24.1", "safetensors>=0.4")
    .workdir("/root/app")
    .add_local_dir("ia-service/app", remote_path="/root/app/app")
    .add_local_dir("ia-service/data", remote_path="/root/app/data")
    .add_local_dir("ia-service/modelo", remote_path="/root/app/modelo")
)


@app.function(
    image=image,
    gpu="T4",
    volumes={"/modelos": modelos},
    secrets=[modal.Secret.from_name("panda-ia")],
    timeout=300,
    scaledown_window=300,
    min_containers=0,
)
@modal.concurrent(max_inputs=4)
@modal.asgi_app()
def web():
    from app.main import create_app

    return create_app()


# Alternativa CPU (sin GPU). Útil si la cuenta Modal no tiene billing para GPU.
@app.function(
    image=image,
    volumes={"/modelos": modelos},
    secrets=[modal.Secret.from_name("panda-ia-cpu")],
    timeout=300,
    scaledown_window=300,
    min_containers=0,
)
@modal.concurrent(max_inputs=2)
@modal.asgi_app()
def web_cpu():
    from app.main import create_app

    return create_app()
