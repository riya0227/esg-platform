from django.shortcuts import render, redirect, get_object_or_404
from .models import ESGReport
from prism_esg.modules.pipeline import run_full_pipeline

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages

from prism_esg.modules.pdf_loader import extract_pages
from prism_esg.modules.chunking import chunk_page
from prism_esg.modules.embeddings import build_embeddings
from prism_esg.modules.retrieval import semantic_search


# -----------------------------
# PUBLIC VIEWS
# -----------------------------

def home(request):
    return render(request, 'dashboard/home.html')


def contact(request):
    return render(request, "dashboard/contact.html")


def about(request):
    return render(request, "dashboard/about.html")


def login_view(request):
    if request.method == "POST":
        email = request.POST.get("email")
        password = request.POST.get("password")

        user = authenticate(request, username=email, password=password)

        if user is not None:
            login(request, user)
            return redirect("dashboard")
        else:
            messages.error(request, "Invalid email or password")

    return render(request, "dashboard/login.html")


def logout_view(request):
    logout(request)
    return redirect("login")


# -----------------------------
# PROTECTED VIEWS
# -----------------------------

@login_required
def dashboard(request):
    reports = ESGReport.objects.filter(user=request.user)

    esg_data = {
        "environmental": 72,
        "social": 65,
        "governance": 80
    }

    return render(request, 'dashboard/dashboard.html', {
        'reports': reports,
        'esg_data': esg_data
    })


@login_required
def upload_report(request):
    if request.method == 'POST':
        title = request.POST.get('title')
        pdf = request.FILES.get('pdf_file')

        report = ESGReport.objects.create(
            user=request.user,
            title=title,
            pdf_file=pdf,
            status='pending'
        )

        pdf_path = report.pdf_file.path

        result = run_full_pipeline(pdf_path, str(report.id))

        scores = result["scores"]
        full_text = result["full_text"]

        report.environmental_score = scores.get("E", 0)
        report.social_score = scores.get("S", 0)
        report.governance_score = scores.get("G", 0)
        report.extracted_text = full_text
        report.status = "processed"
        report.save()

        return redirect('report_list')

    return render(request, 'dashboard/upload.html')


@login_required
def report_list(request):
    reports = ESGReport.objects.filter(user=request.user).order_by('-uploaded_at')
    return render(request, 'dashboard/reports.html', {'reports': reports})


@login_required
def delete_report(request, report_id):
    report = get_object_or_404(ESGReport, id=report_id)
    report.delete()
    return redirect('report_list')


@login_required
def edit_report(request, report_id):
    report = get_object_or_404(ESGReport, id=report_id)

    if request.method == "POST":
        new_title = request.POST.get("title")
        new_file = request.FILES.get("pdf_file")

        if new_title and new_title.strip():
            report.title = new_title

        if new_file:
            report.pdf_file = new_file

            pdf_path = report.pdf_file.path
            result = run_full_pipeline(pdf_path, str(report.id))

            scores = result["scores"]
            report.environmental_score = scores.get("E", 0)
            report.social_score = scores.get("S", 0)
            report.governance_score = scores.get("G", 0)
            report.extracted_text = result["full_text"]
            report.status = "processed"

        report.save()
        return redirect('report_list')

    return render(request, 'dashboard/edit_report.html', {'report': report})


@login_required
def analytics(request):
    reports = ESGReport.objects.filter(user=request.user)

    total_reports = reports.count()
    processed_reports = reports.filter(status='processed').count()
    pending_reports = reports.filter(status='pending').count()

    context = {
        "reports": reports,
        "total_reports": total_reports,
        "processed_reports": processed_reports,
        "pending_reports": pending_reports,
    }

    return render(request, "dashboard/analytics.html", context)


@login_required
def gap_analysis(request):
    return render(request, "dashboard/gap_analysis.html")


@login_required
def profile(request):

    if request.method == "POST":
        full_name = request.POST.get("full_name")
        email = request.POST.get("email")

        # ---- Split full name safely ----
        if full_name:
            parts = full_name.strip().split(" ", 1)
            request.user.first_name = parts[0]
            request.user.last_name = parts[1] if len(parts) > 1 else ""

        # ---- Update email ----
        request.user.email = email

        request.user.save()

        messages.success(request, "Profile updated successfully!")

        return redirect("profile")  # 🔥 IMPORTANT (refresh page)

    return render(request, 'dashboard/profile.html')


@login_required
def report_detail(request):
    return render(request, "dashboard/report_detail.html")


@login_required
def search_view(request):

    results = None

    if request.method == "POST":
        query = request.POST.get("query")

        pdf_path = "media/reports/HUL_2023-2024_BRSR_zHbKIW2.pdf"

        chunks = []

        for page_number, text in extract_pages(pdf_path):
            page_chunks = chunk_page(
                document_id="TEST_DOC",
                page_number=page_number,
                raw_text=text
            )
            chunks.extend(page_chunks)

        embeddings = build_embeddings(chunks)
        results = semantic_search(query, embeddings, chunks)

    return render(request, "dashboard/search.html", {"results": results})



import re
from django.contrib.auth.models import User

def signup_view(request):
    if request.method == "POST":
        email = request.POST.get("email")
        password = request.POST.get("password")
        confirm_password = request.POST.get("confirm_password")

        # ---- VALIDATIONS ----

        if not email or not password or not confirm_password:
            messages.error(request, "All fields are required")

        elif User.objects.filter(email=email).exists():
            messages.error(request, "Email already exists")

        elif password != confirm_password:
            messages.error(request, "Passwords do not match")

        elif len(password) < 8:
            messages.error(request, "Password must be at least 8 characters")

        elif not re.search(r"[A-Z]", password):
            messages.error(request, "Password must contain at least one uppercase letter")

        elif not re.search(r"[0-9]", password):
            messages.error(request, "Password must contain at least one number")

        else:
            User.objects.create_user(
                username=email,   # email used as username
                email=email,
                password=password
            )

            messages.success(request, "Account created successfully. Please login.")
            return redirect("home")

    return render(request, "dashboard/signup.html")



from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from django.http import HttpResponse
from django.contrib.auth.decorators import login_required

@login_required
def export_dashboard_pdf(request):
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = 'attachment; filename="dashboard_report.pdf"'

    p = canvas.Canvas(response, pagesize=letter)

    reports = ESGReport.objects.filter(user=request.user)

    y = 750
    p.setFont("Helvetica", 12)

    p.drawString(50, y, "PrismESG Dashboard Report")
    y -= 30

    for r in reports:
        p.drawString(50, y, f"Title: {r.title}")
        y -= 20
        p.drawString(70, y, f"E: {r.environmental_score}  S: {r.social_score}  G: {r.governance_score}")
        y -= 30

        if y < 100:
            p.showPage()
            y = 750

    p.save()
    return response

@login_required
def export_analytics_pdf(request):
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = 'attachment; filename="analytics_report.pdf"'

    p = canvas.Canvas(response, pagesize=letter)

    reports = ESGReport.objects.filter(user=request.user)

    total = reports.count()
    processed = reports.filter(status='processed').count()
    pending = reports.filter(status='pending').count()

    p.setFont("Helvetica", 14)
    p.drawString(50, 750, "Analytics Summary")

    p.setFont("Helvetica", 12)
    p.drawString(50, 700, f"Total Reports: {total}")
    p.drawString(50, 670, f"Processed: {processed}")
    p.drawString(50, 640, f"Pending: {pending}")

    p.save()
    return response