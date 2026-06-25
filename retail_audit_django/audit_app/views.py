from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth import views as auth_views
from django.contrib import messages
from django.views.generic import ListView, UpdateView, DeleteView, DetailView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy
from .models import Product
from .ai_utils import detect_objects, get_image_embedding
from pgvector.django import CosineDistance
import numpy as np
from PIL import ImageDraw, Image
import os
import uuid

# Similarity score threshold for a product to be considered matched (1 - CosineDistance)
MATCH_THRESHOLD = 0.5

@login_required
def dashboard(request):
    return render(request, 'dashboard.html')

@login_required
def manage_inventory(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        threshold = request.POST.get('threshold')
        stock = request.POST.get('stock')
        image = request.FILES.get('image')
        
        if name and image:
            try:
                # Validate and parse input parameters defensively
                threshold_val = int(threshold) if threshold else 5
                stock_val = int(stock) if stock else 10
                
                if threshold_val < 0 or stock_val < 0:
                    raise ValueError("Threshold and stock must be non-negative integers.")
                
                Product.objects.create(
                    name=name,
                    shelf_threshold=threshold_val,
                    backroom_stock=stock_val,
                    reference_image=image
                )
                messages.success(request, f"Product '{name}' added successfully with AI reference.")
                return redirect('manage_inventory')
            except ValueError as ve:
                messages.error(request, f"Validation Error: {ve}")
            except Exception as e:
                messages.error(request, f"Error creating product: {e}")
            
    products = Product.objects.all()
    return render(request, 'manage_inventory.html', {'products': products})

@login_required
def scan_shelf(request):
    if request.method == 'POST':
        image = request.FILES.get('shelf_image')
        if not image:
            messages.error(request, "Please capture or upload an image.")
            return redirect('scan_shelf')

        full_path = None
        try:
            # Save temp file for processing
            from django.core.files.storage import default_storage
            from django.core.files.base import ContentFile
            
            # Ensure we are reading from the start of the file
            image.seek(0)
            file_content = image.read()
            
            if len(file_content) == 0:
                messages.error(request, "Uploaded image is empty.")
                return redirect('scan_shelf')

            # Generate unique name for temp upload to prevent file collisions
            scan_uuid = uuid.uuid4().hex
            path = default_storage.save(f'tmp/audit_{scan_uuid}.jpg', ContentFile(file_content))
            full_path = default_storage.path(path)

            # Verify it's a valid image before proceeding
            from PIL import UnidentifiedImageError
            try:
                with Image.open(full_path) as test_img:
                    test_img.verify()
            except UnidentifiedImageError:
                # Cleanup and error out
                if os.path.exists(full_path):
                    os.remove(full_path)
                messages.error(request, "The uploaded file is not a valid image.")
                return redirect('scan_shelf')

            # 1. Detection
            detections = detect_objects(full_path)
            
            results = []
            detected_map = {}
            
            img_pil = Image.open(full_path)
            draw = ImageDraw.Draw(img_pil)

            # 2. Recognition & Visualizing
            for det in detections:
                crop_emb = get_image_embedding(det['crop'])
                
                # Query nearest neighbor using CosineDistance directly via PGVector
                match = Product.objects.annotate(
                    distance=CosineDistance('feature_vector', crop_emb)
                ).filter(distance__isnull=False).order_by('distance').first()
                
                best_score = 0.0
                best_product = None
                
                if match is not None:
                    # Similarity = 1 - CosineDistance
                    best_score = 1.0 - float(match.distance)
                    best_product = match
                
                print(f"Detection: Best Score: {best_score:.2f}, Match: {best_product.name if best_product else 'None'}")
                
                match_name = "Unknown"
                if best_score > MATCH_THRESHOLD and best_product:
                     match_name = best_product.name
                     if best_product.id not in detected_map:
                         detected_map[best_product.id] = {'product': best_product, 'count': 0}
                     detected_map[best_product.id]['count'] += 1
                
                results.append({
                    'box': det['box'],
                    'match': match_name,
                    'score': best_score
                })

                draw.rectangle(det['box'], outline="red", width=3)
                draw.text((det['box'][0], det['box'][1]), f"{match_name} ({best_score:.2f})", fill="red")

            # Clean up the raw uploaded temp image immediately to prevent disk leak
            if os.path.exists(full_path):
                os.remove(full_path)
                full_path = None

            # Save annotated image with unique filename to prevent race conditions
            result_relative_path = f'tmp/annotated_{scan_uuid}.jpg'
            result_path = default_storage.path(result_relative_path)
            os.makedirs(os.path.dirname(result_path), exist_ok=True)
            img_pil.save(result_path)
            
            context = {
                'image_url': default_storage.url(result_relative_path),
                'detected_products': detected_map.values(),
                'raw_results': results
            }
            return render(request, 'scan.html', context)
            
        except Exception as e:
            print(f"Error in scan_shelf: {e}")
            # Ensure raw temp file is cleaned up on exception
            if full_path and os.path.exists(full_path):
                os.remove(full_path)
            messages.error(request, "An error occurred during scanning. Please try again.")
            return redirect('scan_shelf')

    return render(request, 'scan.html')

@login_required
def confirm_audit(request, product_name):
    product = get_object_or_404(Product, name=product_name)
    messages.info(request, f"Audit Confirmed for {product_name}. Checking thresholds...")
    
    if 0 < product.shelf_threshold:
        if product.backroom_stock > 0:
             messages.warning(request, f"Action: Restock {product_name} from Backroom.")
        else:
             messages.error(request, f"Action: Order {product_name} from supplier!")
    
    return redirect('dashboard')

# --- Inventory CRUD ---

class ProductDetailView(LoginRequiredMixin, DetailView):
    model = Product
    template_name = 'product_detail.html'
    context_object_name = 'product'

class ProductListView(LoginRequiredMixin, ListView):
    model = Product
    template_name = 'product_list.html'
    context_object_name = 'products'

class StockListView(LoginRequiredMixin, ListView):
    model = Product
    template_name = 'view_inventory.html'
    context_object_name = 'products'

class ProductUpdateView(LoginRequiredMixin, UpdateView):
    model = Product
    template_name = 'product_update.html'
    fields = ['name', 'shelf_threshold', 'backroom_stock']
    success_url = reverse_lazy('product_list')

    def form_valid(self, form):
        messages.success(self.request, f"Product '{form.instance.name}' updated successfully.")
        return super().form_valid(form)

class ProductDeleteView(LoginRequiredMixin, DeleteView):
    model = Product
    template_name = 'product_confirm_delete.html'
    success_url = reverse_lazy('product_list')

    def delete(self, request, *args, **kwargs):
        messages.success(self.request, "Product deleted successfully.")
        return super().delete(request, *args, **kwargs)