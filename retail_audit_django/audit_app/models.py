from django.db import models
from pgvector.django import VectorField
from .ai_utils import get_image_embedding, detect_objects
import numpy as np

class Product(models.Model):
    name = models.CharField(max_length=100)
    shelf_threshold = models.IntegerField(default=5)
    backroom_stock = models.IntegerField(default=10)
    reference_image = models.ImageField(upload_to='product_refs/')
    feature_vector = VectorField(dimensions=2048, null=True, blank=True)

    def save(self, *args, **kwargs):
        # Check if this is an existing instance to see if image changed
        is_new = self.pk is None
        image_changed = False
        
        if not is_new:
            try:
                old_instance = Product.objects.get(pk=self.pk)
                if old_instance.reference_image != self.reference_image:
                    image_changed = True
            except Product.DoesNotExist:
                pass # Should not happen, but treat as new
        else:
            image_changed = True

        # Save first to ensure file is on disk
        super().save(*args, **kwargs)

        # Only regenerate embedding if image changed or vector is missing
        if (image_changed or self.feature_vector is None) and self.reference_image:
            try:
                print(f"Generating embedding for {self.name}...")
                
                # Attempt to find the object in the reference image
                detections = detect_objects(self.reference_image.path)
                if detections:
                    print(f"Object detected in reference image. Using crop for embedding.")
                    target_image = detections[0]['crop']
                else:
                    print(f"No object detected. Using full reference image.")
                    target_image = self.reference_image.path
                
                embedding = get_image_embedding(target_image)
                # Convert embedding to list of floats for pgvector compatibility
                self.feature_vector = embedding.tolist()
                
                # Save ONLY the vector field to avoid recursion or extra overhead
                super().save(update_fields=['feature_vector'])
            except Exception as e:
                print(f"Error generating embedding: {e}")

    def get_embedding(self):
        if self.feature_vector is not None:
            return np.array(self.feature_vector)
        return None

    def __str__(self):
        return self.name

