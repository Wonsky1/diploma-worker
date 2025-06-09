from pydantic import BaseModel
from core.config import settings
from workers.base.worker import Worker
from typing import Tuple, Dict, Any, Type, Optional, List, Union
from logger.logger_config import logger
import json
import asyncio

from langchain_ollama import ChatOllama
from langchain.callbacks.manager import CallbackManager
from langchain.prompts import ChatPromptTemplate
from langchain.schema import StrOutputParser
from langchain_core.runnables import RunnablePassthrough


class ModelPricing:
    # Default pricing - will be used for Ollama models since they're self-hosted
    DEFAULT_INPUT = 0.0
    DEFAULT_OUTPUT = 0.0

    @classmethod
    def get_pricing(cls, model: str) -> Tuple[float, float]:
        """Get the pricing for a model (input and output costs per 1k tokens)."""
        model = model.lower()
        return cls.DEFAULT_INPUT, cls.DEFAULT_OUTPUT


class LLMWorker(Worker):
    def __init__(self, *args, **kwargs):
        self.model_name = settings.OLLAMA_MODEL if hasattr(settings, "OLLAMA_MODEL") else "llama3.1"
        self.base_url = settings.OLLAMA_BASE_URL if hasattr(settings, "OLLAMA_BASE_URL") else "http://localhost:11434"
        
        self.client = ChatOllama(
            model=self.model_name,
            base_url=self.base_url,
            callback_manager=CallbackManager([])
        )
        
        self.text_chain = self.client | StrOutputParser()
        
        super().__init__(*args, **kwargs)

    async def _generate_text(self, prompt: str) -> dict:
        """Generate free-form text without structured output."""
        prompt_tokens = self._estimate_tokens(prompt)
        
        response = await self.text_chain.ainvoke(prompt)
        
        completion_tokens = self._estimate_tokens(response)
        
        token_usage = {
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
        }

        cost = self._calculate_cost(self.model_name, token_usage)

        result = {
            "result": response,
            "token_usage": token_usage,
            "cost": cost,
        }
        return result

    async def _generate_text_with_output_schema(
        self, prompt: str, output_schema: Type[BaseModel]
    ) -> dict:
        """
        Generate text with structured output according to a Pydantic schema.
        
        Args:
            prompt: The prompt text to send to the LLM
            output_schema: A Pydantic model class defining the expected output structure
        
        Returns:
            A dictionary containing the structured result and usage information
        """
        prompt_tokens = self._estimate_tokens(prompt)
        
        try:
            structured_model = self.client.with_structured_output(output_schema)
            
            result_obj = await structured_model.ainvoke(prompt)
            
            result_dict = result_obj.model_dump()
            result_json = json.dumps(result_dict)
            completion_tokens = self._estimate_tokens(result_json)

            token_usage = {
                "prompt_tokens": prompt_tokens,
                "completion_tokens": completion_tokens,
                "total_tokens": prompt_tokens + completion_tokens,
            }
            
            cost = self._calculate_cost(self.model_name, token_usage)
            
            return {
                "result": result_dict,
                "token_usage": token_usage,
                "cost": cost,
            }
            
        except Exception as e:
            logger.error(f"Error in structured output generation: {str(e)}")
            
            try:
                logger.info("Falling back to direct JSON schema method...")
                
                
                # Create simple chat template
                chat_prompt = ChatPromptTemplate.from_messages([
                    ("system", "You are a helpful assistant that produces valid JSON according to the provided schema."),
                    ("human", f"{prompt}\n\nRespond with JSON only. No explanations.")
                ])
                
                structured_model = self.client.with_structured_output(
                    output_schema,
                    method="json_schema"
                )
                
                chain = chat_prompt | structured_model
                
                result_obj = await chain.ainvoke({})
                
                result_dict = result_obj.model_dump()
                result_json = json.dumps(result_dict)
                completion_tokens = self._estimate_tokens(result_json)
                
                token_usage = {
                    "prompt_tokens": prompt_tokens,
                    "completion_tokens": completion_tokens,
                    "total_tokens": prompt_tokens + completion_tokens,
                }
                
                cost = self._calculate_cost(self.model_name, token_usage)
                
                return {
                    "result": result_dict,
                    "token_usage": token_usage,
                    "cost": cost,
                    "recovery_method": "json_schema"
                }
                
            except Exception as schema_error:
                logger.error(f"JSON schema method failed: {str(schema_error)}")
                
                try:
                    logger.info("Attempting direct text generation...")
                    
                    direct_response = await self._invoke_ollama(f"{prompt}\n\nRespond with valid JSON only.")
                    completion_tokens = self._estimate_tokens(direct_response)
                    
                    token_usage = {
                        "prompt_tokens": prompt_tokens,
                        "completion_tokens": completion_tokens,
                        "total_tokens": prompt_tokens + completion_tokens,
                    }
                    
                    cost = self._calculate_cost(self.model_name, token_usage)
                    
                    try:
                        json_str = self._extract_json(direct_response)
                        if not json_str:
                            json_str = direct_response
                            
                        parsed = output_schema.model_validate_json(json_str)
                        
                        return {
                            "result": parsed.model_dump(),
                            "token_usage": token_usage,
                            "cost": cost,
                            "recovery_method": "direct_extraction"
                        }
                    except Exception as parse_error:
                        logger.error(f"Failed to parse direct response: {str(parse_error)}")
                        
                        # Return raw response
                        return {
                            "result": direct_response,
                            "token_usage": token_usage,
                            "cost": cost,
                            "error": f"Failed to parse as structured output: {str(parse_error)}"
                        }
                
                except Exception as final_error:
                    logger.error(f"All parsing methods failed: {str(final_error)}")
                    return {
                        "result": str(final_error),
                        "token_usage": {"prompt_tokens": prompt_tokens, "completion_tokens": 0, "total_tokens": prompt_tokens},
                        "cost": 0,
                        "error": "All parsing methods failed"
                    }

    def _extract_json(self, text: str) -> Optional[str]:
        """
        Extract JSON string from text that might contain other content.
        
        Args:
            text: Text that might contain JSON
            
        Returns:
            JSON string if found, None otherwise
        """
        try:
            # Try to find JSON between triple backticks
            import re
            json_match = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', text)
            if json_match:
                return json_match.group(1).strip()
            
            # Try to find JSON between curly braces
            json_match = re.search(r'(\{[\s\S]*\})', text)
            if json_match:
                return json_match.group(1).strip()
                
            return None
        except Exception:
            return None

    async def _invoke_ollama(self, prompt: str) -> str:
        """Invokes Ollama and returns the generated text."""
        try:
            # Create a fresh instance each time to avoid any state issues
            llm = ChatOllama(
                model=self.model_name,
                base_url=self.base_url,
                callback_manager=CallbackManager([])
            )
            
            chain = llm | StrOutputParser()
            response = await chain.ainvoke(prompt)
            return response
        except Exception as e:
            logger.error(f"Error calling Ollama: {str(e)}")
            raise ValueError(f"No response from Ollama received: {str(e)}")

    @staticmethod
    def _estimate_tokens(text: str) -> int:
        """
        Estimate the number of tokens in a string.
        This is a very rough estimate: ~4 characters per token for English text.
        """
        return len(text) // 4 + 1

    @staticmethod
    def _calculate_cost(model: str, token_usage: dict) -> float:
        """
        Calculate the approximate cost of the API call based on model and token usage.
        Uses the ModelPricing class for up-to-date pricing information.
        For Ollama, this will be 0 as it's self-hosted.
        """
        prompt_cost_per_1k, completion_cost_per_1k = ModelPricing.get_pricing(model)

        cost = (token_usage.get("prompt_tokens", 0) / 1000) * prompt_cost_per_1k + (
            token_usage.get("completion_tokens", 0) / 1000
        ) * completion_cost_per_1k

        return round(cost, 6)
