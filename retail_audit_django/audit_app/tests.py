from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from unittest.mock import patch
import numpy as np
from PIL import Image
import io

from audit_app.models import Product
from audit_app.ai_utils import cosine_similarity, get_image_embedding, detect_objects

User = get_user_model()

class AIAuditUtilityTests(TestCase):
    """Test suite for local AI utility functions in ai_utils.py."""

    def test_cosine_similarity_correctness(self):
        """Verifies that cosine_similarity calculates the correct score."""
        vec1 = np.array([1.0, 0.0, 0.0])
        vec2 = np.array([1.0, 0.0, 0.0])
        self.assertAlmostEqual(cosine_similarity(vec1, vec2), 1.0)
        
        vec3 = np.array([0.0, 1.0, 0.0])
        self.assertAlmostEqual(cosine_similarity(vec1, vec3), 0.0)

    def test_cosine_similarity_zero_vector(self):
        """Ensures division-by-zero is handled and returns 0.0."""
        vec_zero = np.array([0.0, 0.0, 0.0])
        vec_norm = np.array([1.0, 2.0, 3.0])
        self.assertEqual(cosine_similarity(vec_zero, vec_norm), 0.0)
        self.assertEqual(cosine_similarity(vec_norm, vec_zero), 0.0)

    @patch('audit_app.ai_utils.get_resnet_model')
    def test_resnet_embedding_shape(self, mock_get_resnet):
        """Verifies that the embedding generator outputs a numpy array of shape (2048,)."""
        import torch
        # Mock ResNet model to return a tensor of shape [1, 2048, 1, 1] filled with 0.5
        mock_model = mock_get_resnet.return_value
        mock_model.return_value = torch.ones((1, 2048, 1, 1)) * 0.5
        
        # Create a mock PIL image
        img = Image.new('RGB', (100, 100), color='white')
        emb = get_image_embedding(img)
        
        self.assertIsInstance(emb, np.ndarray)
        self.assertEqual(emb.shape, (2048,))
        self.assertTrue(np.all(emb == 0.5))

    @patch('audit_app.ai_utils.get_yolo_model')
    def test_yolo_detection_handling(self, mock_get_yolo):
        """Checks that detect_objects returns parsed crops and bounding box list."""
        class MockBox:
            def __init__(self):
                self.xyxy = [torch.tensor([10.0, 20.0, 50.0, 60.0])]

        class MockResult:
            def __init__(self):
                self.boxes = [MockBox()]

        import torch
        # Mock YOLO model to return mock boxes
        mock_model = mock_get_yolo.return_value
        mock_model.return_value = [MockResult()]

        # Save dummy image for test
        img = Image.new('RGB', (100, 100), color='white')
        img_byte_arr = io.BytesIO()
        img.save(img_byte_arr, format='JPEG')
        img_byte_arr.seek(0)
        
        # We need a real file path since Image.open is called inside
        with patch('PIL.Image.open', return_value=img):
            detections = detect_objects('dummy_path.jpg')
            
        self.assertEqual(len(detections), 1)
        self.assertEqual(detections[0]['box'], [10, 20, 50, 60])
        self.assertIsInstance(detections[0]['crop'], Image.Image)


class ProductModelTests(TestCase):
    """Test suite for the Product model save hooks and embeddings."""

    @patch('audit_app.models.detect_objects')
    @patch('audit_app.models.get_image_embedding')
    def test_product_save_generates_embedding(self, mock_get_emb, mock_detect):
        """Asserts that saving a product automatically calls YOLO + ResNet to set vectors."""
        mock_detect.return_value = [{'box': [10, 10, 50, 50], 'crop': Image.new('RGB', (40, 40))}]
        mock_get_emb.return_value = np.ones((2048,)) * 0.75
        
        # Mock reference image file
        image_file = SimpleUploadedFile("product.jpg", b"file_content", content_type="image/jpeg")
        
        product = Product.objects.create(
            name="Mock Product",
            shelf_threshold=5,
            backroom_stock=10,
            reference_image=image_file
        )
        
        self.assertIsNotNone(product.feature_vector)
        self.assertEqual(len(product.feature_vector), 2048)
        self.assertAlmostEqual(product.feature_vector[0], 0.75)
        
        # Verify get_embedding returns it as numpy array
        emb = product.get_embedding()
        self.assertIsInstance(emb, np.ndarray)
        self.assertEqual(emb.shape, (2048,))

    @patch('audit_app.models.detect_objects')
    def test_product_save_silent_fail_on_corrupt_image(self, mock_detect):
        """Ensures that exceptions in embedding generation don't crash save but fail silently."""
        # Cause save to raise exception during YOLO detection
        mock_detect.side_effect = Exception("Model initialization error")
        
        image_file = SimpleUploadedFile("product.jpg", b"file_content", content_type="image/jpeg")
        
        # Save should run successfully without raising the exception
        product = Product.objects.create(
            name="Fragile Product",
            shelf_threshold=3,
            backroom_stock=2,
            reference_image=image_file
        )
        
        self.assertIsNone(product.feature_vector)


class ShelfAuditViewTests(TestCase):
    """Test suite for Django dashboard, inventory management, and scanning views."""

    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(username="auditor", password="securepassword")
        
        # Create a mock product for matching tests
        image_file = SimpleUploadedFile("coke.jpg", b"coke_image", content_type="image/jpeg")
        with patch('audit_app.models.detect_objects', return_value=[]), \
             patch('audit_app.models.get_image_embedding', return_value=np.ones((2048,))):
            self.product = Product.objects.create(
                name="Coca-Cola",
                shelf_threshold=5,
                backroom_stock=15,
                reference_image=image_file
            )

    def test_dashboard_login_required(self):
        """Verifies that unauthorized users are redirected to the login page."""
        response = self.client.get(reverse('dashboard'))
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login/', response.url)

    def test_manage_inventory_post_invalid_stock(self):
        """Asserts that posting invalid stock/threshold returns validation error instead of 500."""
        self.client.login(username="auditor", password="securepassword")
        
        image_file = SimpleUploadedFile("product.jpg", b"image_data", content_type="image/jpeg")
        response = self.client.post(reverse('manage_inventory'), {
            'name': 'Invalid Input Product',
            'threshold': '-5', # Invalid negative
            'stock': 'abc',    # Invalid text
            'image': image_file
        })
        
        # Should render redirect or page with errors instead of returning 500
        self.assertEqual(response.status_code, 200) # Re-renders list page
        # Check that error message exists in response messages
        messages = list(response.context['messages'])
        self.assertTrue(any("Validation Error" in m.message for m in messages))

    @patch('audit_app.views.detect_objects')
    @patch('audit_app.views.get_image_embedding')
    def test_scan_shelf_success(self, mock_get_emb, mock_detect):
        """Tests scan_shelf with a mock image returns 200 and matches correctly via database."""
        self.client.login(username="auditor", password="securepassword")
        
        # Setup mock detection
        mock_detect.return_value = [{'box': [10, 10, 40, 40], 'crop': Image.new('RGB', (30, 30))}]
        # Return same embedding (all 1s) as Coca-Cola reference product to trigger a high-score match
        mock_get_emb.return_value = np.ones((2048,))
        
        image_file = SimpleUploadedFile("shelf.jpg", b"shelf_image_data", content_type="image/jpeg")
        
        # Mock file write / read for PIL save operations in the view
        with patch('PIL.Image.open', return_value=Image.new('RGB', (100, 100), color='white')), \
             patch('PIL.Image.Image.save'):
            response = self.client.post(reverse('scan_shelf'), {'shelf_image': image_file})
            
        self.assertEqual(response.status_code, 200)
        self.assertIn('detected_products', response.context)
        detected_list = list(response.context['detected_products'])
        self.assertEqual(len(detected_list), 1)
        self.assertEqual(detected_list[0]['product'].name, "Coca-Cola")
        self.assertEqual(detected_list[0]['count'], 1)

    def test_scan_shelf_invalid_image(self):
        """Tests that uploading an empty or corrupt file to scan_shelf redirects with a flash message."""
        self.client.login(username="auditor", password="securepassword")
        
        # Empty text file uploaded
        bad_file = SimpleUploadedFile("not_an_image.txt", b"", content_type="text/plain")
        
        response = self.client.post(reverse('scan_shelf'), {'shelf_image': bad_file})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.endswith(reverse('scan_shelf')))
