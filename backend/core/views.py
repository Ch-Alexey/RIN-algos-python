import subprocess
from pathlib import Path

from django.http import FileResponse, HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt


BASE_DIR = Path(__file__).resolve().parent.parent
UPLOAD_DIR = BASE_DIR / "uploads"
RESULT_DIR = BASE_DIR / "results"
CPP_PROGRAM = BASE_DIR / "approxymationDenoiseALG2025"
CPP_PROGRAM_EXE = BASE_DIR / "approxymationDenoiseALG2025.exe"

UPLOAD_DIR.mkdir(exist_ok=True)
RESULT_DIR.mkdir(exist_ok=True)


def health_check(_request):
    return JsonResponse({"status": "ok"}, status=200)


def home(_request):
    return JsonResponse({"message": "Server is running"}, status=200)


@csrf_exempt
def process_image(request):
    if request.method != "POST":
        return HttpResponse("Method not allowed", status=405)

    image_file = request.FILES.get("image")
    algo = request.POST.get("algorithm", "1")

    if image_file is None:
        return HttpResponse("No image uploaded", status=400)

    filename = Path(image_file.name).name
    input_path = UPLOAD_DIR / filename
    output_path = RESULT_DIR / f"result_{filename}"

    with input_path.open("wb+") as dst:
        for chunk in image_file.chunks():
            dst.write(chunk)

    cpp_program_path = CPP_PROGRAM if CPP_PROGRAM.exists() else CPP_PROGRAM_EXE
    if not cpp_program_path.exists():
        return HttpResponse(f"C++ program not found at: {CPP_PROGRAM}", status=500)

    try:
        subprocess.run(
            [str(cpp_program_path), str(input_path), str(output_path), str(algo)],
            capture_output=True,
            text=True,
            check=True,
        )
    except subprocess.CalledProcessError as exc:
        return HttpResponse(f"C++ program failed: {exc.stderr}", status=500)

    if not output_path.exists():
        return HttpResponse(f"Output file was not created at: {output_path}", status=500)

    return FileResponse(output_path.open("rb"), content_type="image/png")
