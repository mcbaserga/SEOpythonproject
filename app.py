from flask import Flask, render_template, request
import csv
import io
import requests
from bs4 import BeautifulSoup
from urllib.parse import urlparse


app = Flask(__name__)


def _normalise_url(raw_url: str) -> str:
    """Ensure the provided URL includes a scheme so requests can fetch it."""
    parsed = urlparse(raw_url)
    if parsed.scheme:
        return raw_url
    return f"https://{raw_url}"


def crawl_and_extract(url: str) -> dict:
    """Fetch a URL and return its meta title and meta description."""
    cleaned_url = _normalise_url(url.strip())
    if not cleaned_url:
        return {"url": url, "error": "URL is empty."}

    try:
        response = requests.get(
            cleaned_url,
            headers={"User-Agent": "MetaCrawler/1.0"},
            timeout=10,
        )
        response.raise_for_status()
    except requests.RequestException as exc:
        return {"url": cleaned_url, "error": str(exc)}

    soup = BeautifulSoup(response.text, "html.parser")

    title_tag = soup.find("title")
    meta_title = title_tag.get_text(strip=True) if title_tag else ""

    description_tag = soup.find("meta", attrs={"name": "description"})
    meta_description = (
        description_tag.get("content", "").strip() if description_tag else ""
    )

    return {
        "url": cleaned_url,
        "meta_title": meta_title,
        "meta_description": meta_description,
        "error": "" if (meta_title or meta_description) else "Meta tags not found.",
    }


def process_urls(urls: list[str]) -> list:
    """Collect crawl results for each provided URL."""
    cleaned_urls = [url.strip() for url in urls if url and url.strip()]
    return [crawl_and_extract(url) for url in cleaned_urls]


def extract_urls_from_file(upload) -> tuple[list[str], str]:
    """Read URLs from an uploaded text or CSV file."""
    if not upload or upload.filename == "":
        return [], "Please upload a file containing URLs."

    try:
        content = upload.read()
    except OSError as exc:
        return [], f"Unable to read uploaded file: {exc}"

    if not content:
        return [], "Uploaded file is empty."

    decoded_text = None
    for encoding in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            decoded_text = content.decode(encoding)
            break
        except UnicodeDecodeError:
            continue

    if decoded_text is None:
        return [], "Unable to decode file. Please upload UTF-8 or Latin-1 encoded files."

    urls: list[str] = []
    reader = csv.reader(io.StringIO(decoded_text))
    for row in reader:
        for value in row:
            value = value.strip()
            if value:
                urls.append(value)

    if not urls:
        return [], "No URLs were found in the uploaded file."

    return urls, ""


@app.route("/", methods=["GET", "POST"])
def index():
    results = []
    errors: list[str] = []
    form_values = {
        "input_mode": request.form.get("input_mode", "single"),
        "single_url": request.form.get("single_url", ""),
        "urls": request.form.get("urls", ""),
    }

    if request.method == "POST":
        mode = form_values["input_mode"]
        urls_to_process: list[str] = []

        if mode == "single":
            single_url = form_values["single_url"].strip()
            if single_url:
                urls_to_process.append(single_url)
            else:
                errors.append("Please provide a URL to crawl.")
        elif mode == "multiple":
            multiline_input = form_values["urls"]
            urls_to_process.extend(
                [line.strip() for line in multiline_input.splitlines() if line.strip()]
            )
            if not urls_to_process:
                errors.append("Please enter at least one URL in the textarea.")
        elif mode == "file":
            uploaded_file = request.files.get("url_file")
            urls_from_file, file_error = extract_urls_from_file(uploaded_file)
            if file_error:
                errors.append(file_error)
            else:
                urls_to_process.extend(urls_from_file)
        else:
            errors.append("Unsupported input mode selected.")

        if not errors and urls_to_process:
            results = process_urls(urls_to_process)

    return render_template(
        "index.html", results=results, errors=errors, form_values=form_values
    )


if __name__ == "__main__":
    app.run(debug=True)


