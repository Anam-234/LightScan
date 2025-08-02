import os
import io
import logging
from typing import List, Tuple, Dict
import fitz  # PyMuPDF
from pdf2image import convert_from_path
import numpy as np
from PIL import Image
from config import Config

logger = logging.getLogger(__name__)

class PDFProcessor:
    """
    Convert PDF blueprints to high-resolution images for processing
    """
    
    def __init__(self):
        self.dpi = Config.PDF_DPI
        
    def convert_pdf_to_images(self, pdf_path: str) -> List[Tuple[np.ndarray, Dict]]:
        """
        Convert PDF to list of images with metadata
        
        Args:
            pdf_path: Path to the PDF file
            
        Returns:
            List of tuples (image_array, sheet_info)
        """
        try:
            logger.info(f"Converting PDF to images: {pdf_path}")
            
            # Method 1: Try using pdf2image (better for complex layouts)
            try:
                images_pil = convert_from_path(
                    pdf_path, 
                    dpi=self.dpi,
                    output_folder=None,
                    first_page=None,
                    last_page=None,
                    fmt='RGB'
                )
                
                images = []
                for i, pil_image in enumerate(images_pil):
                    # Convert PIL to numpy array
                    np_image = np.array(pil_image)
                    
                    sheet_info = {
                        'name': f'Sheet_{i+1}',
                        'page_number': i + 1,
                        'size': np_image.shape[:2],
                        'conversion_method': 'pdf2image'
                    }
                    
                    images.append((np_image, sheet_info))
                
                logger.info(f"Successfully converted {len(images)} pages using pdf2image")
                return images
                
            except Exception as e:
                logger.warning(f"pdf2image failed: {str(e)}, trying PyMuPDF")
                
                # Method 2: Fallback to PyMuPDF
                return self._convert_with_pymupdf(pdf_path)
                
        except Exception as e:
            logger.error(f"Error converting PDF to images: {str(e)}")
            return []
    
    def _convert_with_pymupdf(self, pdf_path: str) -> List[Tuple[np.ndarray, Dict]]:
        """Convert PDF using PyMuPDF as fallback"""
        try:
            doc = fitz.open(pdf_path)
            images = []
            
            # Calculate matrix for high DPI
            mat = fitz.Matrix(self.dpi / 72, self.dpi / 72)
            
            for page_num in range(len(doc)):
                page = doc.load_page(page_num)
                
                # Render page to image
                pix = page.get_pixmap(matrix=mat)
                
                # Convert to PIL Image
                img_data = pix.tobytes("ppm")
                pil_image = Image.open(io.BytesIO(img_data))
                
                # Convert to numpy array
                np_image = np.array(pil_image)
                
                sheet_info = {
                    'name': f'Sheet_{page_num + 1}',
                    'page_number': page_num + 1,
                    'size': np_image.shape[:2],
                    'conversion_method': 'pymupdf'
                }
                
                images.append((np_image, sheet_info))
            
            doc.close()
            
            logger.info(f"Successfully converted {len(images)} pages using PyMuPDF")
            return images
            
        except Exception as e:
            logger.error(f"PyMuPDF conversion failed: {str(e)}")
            return []
    
    def extract_text_from_pdf(self, pdf_path: str) -> Dict[int, str]:
        """
        Extract text directly from PDF (useful for tables)
        
        Args:
            pdf_path: Path to PDF file
            
        Returns:
            Dictionary mapping page numbers to extracted text
        """
        try:
            doc = fitz.open(pdf_path)
            text_by_page = {}
            
            for page_num in range(len(doc)):
                page = doc.load_page(page_num)
                text = page.get_text()
                text_by_page[page_num + 1] = text
            
            doc.close()
            
            logger.info(f"Extracted text from {len(text_by_page)} pages")
            return text_by_page
            
        except Exception as e:
            logger.error(f"Error extracting text from PDF: {str(e)}")
            return {}
    
    def get_pdf_info(self, pdf_path: str) -> Dict:
        """
        Get basic information about the PDF
        
        Args:
            pdf_path: Path to PDF file
            
        Returns:
            Dictionary with PDF metadata
        """
        try:
            doc = fitz.open(pdf_path)
            
            info = {
                'page_count': len(doc),
                'title': doc.metadata.get('title', ''),
                'subject': doc.metadata.get('subject', ''),
                'creator': doc.metadata.get('creator', ''),
                'producer': doc.metadata.get('producer', ''),
                'creation_date': doc.metadata.get('creationDate', ''),
                'modification_date': doc.metadata.get('modDate', ''),
            }
            
            # Get page sizes
            page_sizes = []
            for page_num in range(len(doc)):
                page = doc.load_page(page_num)
                rect = page.rect
                page_sizes.append({
                    'page': page_num + 1,
                    'width': rect.width,
                    'height': rect.height
                })
            
            info['page_sizes'] = page_sizes
            
            doc.close()
            
            return info
            
        except Exception as e:
            logger.error(f"Error getting PDF info: {str(e)}")
            return {'page_count': 0, 'error': str(e)}
    
    def save_image(self, image: np.ndarray, output_path: str) -> bool:
        """
        Save numpy array as image file
        
        Args:
            image: Image as numpy array
            output_path: Path to save the image
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # Convert numpy array to PIL Image
            if len(image.shape) == 3:
                pil_image = Image.fromarray(image)
            else:
                pil_image = Image.fromarray(image, mode='L')
            
            # Save image
            pil_image.save(output_path)
            
            logger.debug(f"Saved image to {output_path}")
            return True
            
        except Exception as e:
            logger.error(f"Error saving image: {str(e)}")
            return False
