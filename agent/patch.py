import logging
import pydantic
from typing import Optional
from typing_extensions import Literal

logger = logging.getLogger(__name__)

def patch_openai_service_tier():
    try:
        from openai.types.chat.chat_completion import ChatCompletion
        current_field = ChatCompletion.model_fields.get('service_tier')
        if current_field is not None:
            extended_annotation = Optional[Literal["auto", "default", "flex", "scale", "priority", "on_demand"]]
            new_field = pydantic.fields.FieldInfo(
                annotation=extended_annotation,
                default=current_field.default,
                description=current_field.description,
            )
            ChatCompletion.model_fields['service_tier'] = new_field
            logger.info("Successfully patched openai.types.chat.chat_completion.ChatCompletion service_tier field.")
    except Exception as e:
        logger.warning(f"Failed to patch ChatCompletion service_tier: {e}")

    try:
        from openai.types.chat.chat_completion_chunk import ChatCompletionChunk
        current_field = ChatCompletionChunk.model_fields.get('service_tier')
        if current_field is not None:
            extended_annotation = Optional[Literal["auto", "default", "flex", "scale", "priority", "on_demand"]]
            new_field = pydantic.fields.FieldInfo(
                annotation=extended_annotation,
                default=current_field.default,
                description=current_field.description,
            )
            ChatCompletionChunk.model_fields['service_tier'] = new_field
            logger.info("Successfully patched openai.types.chat.chat_completion_chunk.ChatCompletionChunk service_tier field.")
    except Exception as e:
        logger.warning(f"Failed to patch ChatCompletionChunk service_tier: {e}")

# Apply the patch immediately upon import
patch_openai_service_tier()
