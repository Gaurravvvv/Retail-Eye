# 🛒 Retail-Eye: AI-Powered Shelf Auditing & Inventory Management

Retail-Eye is an intelligent B2B SaaS shelf auditing system designed for real-time inventory management. It uses **YOLOv8** for class-agnostic object detection, **ResNet50** for visual feature embedding extraction, and **PostgreSQL (PGVector)** for native, high-performance similarity search.

---

## 🎨 Professional B2B SaaS Visuals
The interface has been completely redesigned with a modern, high-end enterprise B2B SaaS aesthetic:
* **Color Palette**: Light slate background (`#f8fafc`), clean white container cards (`#ffffff`), and primary indigo accents (`#4f46e5`).
* **Typography**: Clean, professional **Inter** sans-serif font family.
* **Modern Components**: 
  * Interactive, dashed file drag-and-drop/upload cards.
  * Real-time CSS spinner loading animations (`spinner-border`) for active AI audits.
  * Soft-badge status indicators (`Low Stock`, `Good`) with customized alert colors.
  * Structured, hover-active tables for read-only and database views.

---

## 🛠️ Technology Stack

* **Backend Framework**: Django 4.2+ (Python 3.13+)
* **Database**: PostgreSQL 16 with **PGVector** extension (runs in Docker)
* **Object Detection**: YOLOv8 Nano (Ultralytics)
* **Feature Extraction**: ResNet50 (PyTorch, 2048-dimensional embeddings)
* **Design & Styling**: Bootstrap 5.3 + Custom Vanilla CSS Variables

---

## 🧬 AI Scanning & Auditing Pipeline

```mermaid
graph TD
    A[Shelf Image Capture] --> B[YOLOv8 Candidate Detection]
    B --> C[Crop Detected Bounding Boxes]
    C --> D[ResNet50 Feature Extractor]
    D --> E[2048-Dimensional Floating Embedding]
    E --> F[PGVector DB Cosine Distance Comparison]
    F --> G[Nearest Neighbor Candidate Match]
    G --> H[Render Annotated Image & Inventory Counts]
```

### 1. Object Detection (YOLOv8)
* YOLOv8 analyzes the shelf or reference image to locate candidates. It is configured to detect all object categories, enabling multi-product inventories (wrappers, cans, boxes, fruits, bags) to be audited without arbitrary class limitations.
* Bounding boxes are cast to integer pixel coordinates to ensure high-fidelity crops.

### 2. Deep-Learning Embeddings (ResNet50)
* Each candidate crop is normalized (mean/standard deviation) and fed into a PyTorch-loaded ResNet50 model.
* The classification layer is removed, yielding a spatial **2048-dimensional floating-point feature vector** representing textures, colors, shapes, and logos.

### 3. Native Similarity Search (PGVector)
* Product vectors are stored directly inside PostgreSQL using the `pgvector.django.VectorField`.
* Similarity queries are performed directly in the database using PostgreSQL-native **Cosine Distance** annotations (`CosineDistance`), avoiding slow, memory-intensive in-memory Python looping or pickling.
* Matching items must exceed a `MATCH_THRESHOLD` score of **`0.5`** to be identified, handling lighting shifts, shadows, and minor camera tilts. Detections below this threshold are labeled as `Unknown`.

---

## 🚀 Getting Started (Windows Quick-Start)

The application runs in a hybrid configuration: **PostgreSQL/PGVector database runs in Docker**, while the **Django web server runs locally on your host environment**. Only requirements list dependencies are installed. Large weights and media files are excluded from Git tracking.

### 1. Prerequisites
* [Docker Desktop](https://www.docker.com/products/docker-desktop/) installed and running.
* [Python 3.13](https://www.python.org/downloads/) installed on your machine.

### 2. Initial Setup & Launch
A root `run.bat` helper script is provided to manage the environment:
1. Double-click **`run.bat`** (or execute `.\run.bat` in your terminal).
2. Choose **`[1] Start Application`**. The script will automatically:
   * Spin up the PGVector database container.
   * Build the local Python virtual environment (`venv`) and install requirements.
   * Run database migrations and apply schema updates.
   * Start the Django web server locally in a new console window.
   * Launch your default web browser to http://localhost:8000.

#### 🔑 Default Login Credentials
* **Username**: `admin`
* **Password**: `admin`

---

## 🕹️ Control Menu (`run.bat` Options)

| Option | Command Action |
|--------|----------------|
| **`[1]`** | Starts PGVector Docker container, applies migrations, launches the local Django server, and opens http://localhost:8000. |
| **`[2]`** | Shuts down and cleans up the Docker database container. |
| **`[3]`** | Manually runs `makemigrations` and `migrate` inside the local environment. |
| **`[4]`** | Executes the automated test suite. |
| **`[5]`** | Prompts to create a local Django superuser. |
| **`[6]`** | Streams active Docker database logs. |
| **`[7]`** | Exits the batch helper. |

---

## 🧪 Testing
An automated test suite of **10 unit and mock integration tests** is included to verify code changes.

To run the tests, select **`[4]`** in `run.bat` or run:
```bash
cd retail_audit_django
venv\Scripts\python.exe manage.py test audit_app
```

The test scenarios include:
1. `test_cosine_similarity_correctness`: Correct output values for cosine calculations.
2. `test_cosine_similarity_zero_vector`: Graceful handling of empty/zero vectors.
3. `test_resnet_embedding_shape`: Verifies ResNet outputs a flat array of shape (2048,).
4. `test_yolo_detection_handling`: Correct YOLO box and crop dictionary extraction.
5. `test_product_save_generates_embedding`: Model save hook successfully writes vectors as arrays.
6. `test_product_save_silent_fail_on_corrupt_image`: Save hook handles corrupt image errors gracefully.
7. `test_scan_shelf_success`: View successfully runs object recognition and database matches items using PGVector.
8. `test_scan_shelf_invalid_image`: Non-image file uploads trigger proper error redirects.
9. `test_dashboard_login_required`: Security login enforcement checks.
10. `test_manage_inventory_post_invalid_stock`: Text/negative input fields for threshold/stock are validated without 500 crashes.

---

## 🔒 Git Hygiene & Exclusions

To keep the repository light and prevent committing large binary files or secrets, the following elements are excluded in [.gitignore](file:///.gitignore):
* **AI Model Weights**: `yolov8n.pt` (6.2MB) and all `*.pt` files.
* **Environment Variables**: `.env` and all `*.env` secrets files (managed via [.env.example](file:///retail_audit_django/.env.example)).
* **Local Run Cache**: Python `__pycache__/`, `*.pyc`, `venv/` virtual env folders.
* **Uploaded Images & Scans**: `retail_audit_django/media/` and `media/` directories, preventing user upload data from bloating git history.
