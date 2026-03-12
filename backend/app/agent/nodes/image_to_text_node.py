import io
from PIL import Image
import pytesseract
import torch
from transformers import BlipProcessor, BlipForConditionalGeneration
from langsmith import traceable

from app.agent.schema import AgentState, ImageData
from app.core.config import get_settings
from app.utils.logger_utils import get_logger

logger = get_logger(__name__)
settings = get_settings()


class ImageToTextNode:
    """Converts images to text using BLIP captioning and Tesseract OCR."""
    
    def __init__(self):
        self.device = "cpu"
        try:
            self.blip_processor = BlipProcessor.from_pretrained(
                "Salesforce/blip-image-captioning-base"
            )
            self.blip_model = BlipForConditionalGeneration.from_pretrained(
                "Salesforce/blip-image-captioning-base"
            ).to(self.device)
        except Exception as e:
            logger.error(f"Failed to load BLIP model: {e}")
            self.blip_processor = None
            self.blip_model = None
    
    def _process_single_image(self, image_data: ImageData) -> str:
        """Process single image to extract caption and text content."""
        try:
            pil_image = Image.open(io.BytesIO(image_data.image_bytes))
            
            if pil_image.mode not in ('RGB', 'L'):
                pil_image = pil_image.convert('RGB')
            elif pil_image.mode == 'L':
                pil_image = pil_image.convert('RGB')
            
            caption = ""
            ocr_text = ""
            
            if self.blip_model and self.blip_processor:
                try:
                    inputs = self.blip_processor(
                        pil_image,
                        return_tensors="pt"
                    ).to(self.device)
                    out = self.blip_model.generate(**inputs, max_length=50)
                    caption = self.blip_processor.decode(out[0], skip_special_tokens=True)
                    logger.info(f"BLIP caption for {image_data.filename}: {caption}")
                except Exception as e:
                    logger.warning(
                        f"BLIP captioning failed for {image_data.filename}: {str(e)}"
                    )
            
            try:
                ocr_text = pytesseract.image_to_string(pil_image).strip()
                if ocr_text:
                    logger.info(
                        f"OCR extracted {len(ocr_text)} characters "
                        f"from {image_data.filename}"
                    )
            except Exception as e:
                logger.warning(
                    f"Tesseract OCR failed for {image_data.filename}: {str(e)}"
                )
            
            description = f"Image: {image_data.filename}"
            if caption:
                description += f"\nCaption: {caption}"
            if ocr_text and len(ocr_text) >= settings.MIN_OCR_TEXT_LENGTH:
                description += f"\nText content: {ocr_text}"
            
            return description
            
        except Exception as e:
            logger.error(f"Error processing image {image_data.filename}: {str(e)}")
            return f"Image: {image_data.filename} (processing failed)"
    
    @traceable(name="image_to_text", run_type="chain")
    async def process(self, state: AgentState) -> AgentState:
        """Process images to text descriptions if present in state."""
        try:
            images = state.get("images")
            
            if not images:
                state["processed_query"] = state["query"]
                state["image_descriptions"] = []
                logger.info("No images to process")
                return state
            
            descriptions = [
                self._process_single_image(image_data)
                for image_data in images
            ]
            
            combined_query = state["query"]
            if descriptions:
                image_context = "\n\n".join(descriptions)
                combined_query = (
                    f"{state['query']}\n\nImage Context:\n{image_context}"
                )
            
            state["image_descriptions"] = descriptions
            state["processed_query"] = combined_query
            
            logger.info(f"Processed {len(descriptions)} images")
            return state
            
        except Exception as e:
            logger.error(f"Error in image_to_text node: {str(e)}")
            state["error"] = f"Image processing error: {str(e)}"
            state["processed_query"] = state["query"]
            return state


image_to_text_node = ImageToTextNode()