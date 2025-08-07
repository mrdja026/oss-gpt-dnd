#!/usr/bin/env python3
"""
Dual-Mode Tool Detection System for D&D Assistant
Combines oss-gpt native tools (search_web, finance) with custom D&D tools

This module implements a sophisticated tool routing system that can handle both:
1. Native oss-gpt tools (search_web, finance) 
2. Custom D&D tools (roll_dice, attack, etc.)

Key Components:
- ToolRouter: Classifies queries to determine needed tool types
- UnifiedToolManager: Main coordinator for dual-mode tool execution
- NativeToolHandler: Handles oss-gpt native tools
- CustomToolHandler: Handles custom D&D tools
- DualModeResponseParser: Parses responses from both tool types
"""

import json
import logging
import re
import time
from typing import Dict, List, Optional, Union, Any, Tuple
from enum import Enum
from dataclasses import dataclass

# Import configuration
try:
    from dual_mode_config import (
        NATIVE_TOOLS, CUSTOM_TOOL_SCHEMAS, CLASSIFICATION_PATTERNS,
        PERFORMANCE_SETTINGS, FEATURE_FLAGS, NATIVE_TOOL_DESCRIPTIONS,
        CUSTOM_TOOL_PARAMETERS, get_config, is_feature_enabled
    )
except ImportError:
    # Fallback configuration if config file not available
    NATIVE_TOOLS = ["search_web", "finance_price_history", "get_url_content", "finance_company_financials"]
    CLASSIFICATION_PATTERNS = {'native': {}, 'custom': {}, 'dnd_context': []}
    PERFORMANCE_SETTINGS = {'classification_confidence_threshold': 0.6}
    FEATURE_FLAGS = {'enable_dual_mode': True}
    NATIVE_TOOL_DESCRIPTIONS = {}
    CUSTOM_TOOL_PARAMETERS = {}
    def is_feature_enabled(feature): return True

logger = logging.getLogger(__name__)

class ToolType(Enum):
    NATIVE = "native"
    CUSTOM = "custom"
    MIXED = "mixed"
    NONE = "none"

@dataclass
class ToolRequest:
    name: str
    args: Dict[str, Any]
    tool_type: ToolType
    priority: int = 0  # Higher priority tools execute first

@dataclass
class ToolResponse:
    success: bool
    result: Any
    tool_name: str
    tool_type: ToolType
    execution_time: float
    error_message: Optional[str] = None

class ToolClassifier:
    """Classifies queries to determine what types of tools are needed"""
    
    def __init__(self):
        # Load patterns from configuration
        self.native_patterns = CLASSIFICATION_PATTERNS.get('native', {})
        self.custom_patterns = CLASSIFICATION_PATTERNS.get('custom', {})
        self.dnd_context_patterns = CLASSIFICATION_PATTERNS.get('dnd_context', [])
    
    def classify_query(self, query: str) -> Tuple[ToolType, List[str], float]:
        """
        Classify a query to determine tool type needed
        
        Returns:
            (ToolType, [suggested_tools], confidence_score)
        """
        query_lower = query.lower()
        
        # Check for native tool patterns
        native_matches = []
        for tool_name, patterns in self.native_patterns.items():
            for pattern in patterns:
                if re.search(pattern, query_lower):
                    native_matches.append(tool_name)
                    break
        
        # Check for custom tool patterns
        custom_matches = []
        for tool_name, patterns in self.custom_patterns.items():
            for pattern in patterns:
                if re.search(pattern, query_lower):
                    custom_matches.append(tool_name)
                    break
        
        # Check for general D&D context
        dnd_context = any(re.search(pattern, query_lower) for pattern in self.dnd_context_patterns)
        
        # Determine tool type and confidence
        if native_matches and custom_matches:
            return ToolType.MIXED, native_matches + custom_matches, 0.9
        elif native_matches:
            confidence = 0.95 if not dnd_context else 0.8
            return ToolType.NATIVE, native_matches, confidence
        elif custom_matches:
            confidence = 0.95 if dnd_context else 0.8
            return ToolType.CUSTOM, custom_matches, confidence
        elif dnd_context:
            # General D&D query without specific tool indicators
            return ToolType.CUSTOM, [], 0.6
        else:
            # No clear tool indicators
            return ToolType.NONE, [], 0.3

class NativeToolHandler:
    """Handles oss-gpt native tools (search_web, finance, etc.)"""
    
    def __init__(self, client):
        self.client = client
        self.native_tools = NATIVE_TOOLS
    
    def can_handle(self, tool_name: str) -> bool:
        """Check if this handler can process the given tool"""
        return tool_name in self.native_tools
    
    async def execute_tool(self, tool_request: ToolRequest) -> ToolResponse:
        """Execute a native tool via oss-gpt"""
        start_time = time.time()
        
        try:
            # Native tools are handled by oss-gpt itself
            # We just need to acknowledge they were executed
            execution_time = time.time() - start_time
            
            result = {
                "tool": tool_request.name,
                "status": "executed_by_oss_gpt",
                "message": f"Native tool {tool_request.name} executed successfully"
            }
            
            return ToolResponse(
                success=True,
                result=result,
                tool_name=tool_request.name,
                tool_type=ToolType.NATIVE,
                execution_time=execution_time
            )
            
        except Exception as e:
            execution_time = time.time() - start_time
            logger.error(f"Error executing native tool {tool_request.name}: {e}")
            
            return ToolResponse(
                success=False,
                result=None,
                tool_name=tool_request.name,
                tool_type=ToolType.NATIVE,
                execution_time=execution_time,
                error_message=str(e)
            )

class CustomToolHandler:
    """Handles custom D&D tools (roll_dice, attack, etc.)"""
    
    def __init__(self, tool_schemas, execute_tool_func):
        self.tool_schemas = tool_schemas
        self.execute_tool_func = execute_tool_func
    
    def can_handle(self, tool_name: str) -> bool:
        """Check if this handler can process the given tool"""
        return tool_name in self.tool_schemas
    
    async def execute_tool(self, tool_request: ToolRequest) -> ToolResponse:
        """Execute a custom D&D tool"""
        start_time = time.time()
        
        try:
            # Validate parameters
            valid, validation_result = self.validate_parameters(tool_request.name, tool_request.args)
            if not valid:
                execution_time = time.time() - start_time
                return ToolResponse(
                    success=False,
                    result=None,
                    tool_name=tool_request.name,
                    tool_type=ToolType.CUSTOM,
                    execution_time=execution_time,
                    error_message=f"Parameter validation failed: {validation_result}"
                )
            
            # Execute the tool
            result = self.execute_tool_func(tool_request.name, tool_request.args)
            execution_time = time.time() - start_time
            
            return ToolResponse(
                success=True,
                result=result,
                tool_name=tool_request.name,
                tool_type=ToolType.CUSTOM,
                execution_time=execution_time
            )
            
        except Exception as e:
            execution_time = time.time() - start_time
            logger.error(f"Error executing custom tool {tool_request.name}: {e}")
            
            return ToolResponse(
                success=False,
                result=None,
                tool_name=tool_request.name,
                tool_type=ToolType.CUSTOM,
                execution_time=execution_time,
                error_message=str(e)
            )
    
    def validate_parameters(self, tool_name: str, args: Dict[str, Any]) -> Tuple[bool, str]:
        """Validate tool parameters against schema"""
        if tool_name not in self.tool_schemas:
            return False, f"Unknown tool: {tool_name}"
        
        schema = self.tool_schemas[tool_name]
        missing = []
        
        # Check required parameters
        for param in schema["required"]:
            if param not in args:
                missing.append(param)
        
        if missing:
            example = schema["example"]
            return False, {
                "error": f"Missing required parameters: {', '.join(missing)}",
                "example": example,
                "required": schema["required"],
                "optional": schema.get("optional", [])
            }
        
        return True, "Valid"

class DualModeResponseParser:
    """Parses responses that may contain both native and custom tool calls"""
    
    def __init__(self):
        self.classifier = ToolClassifier()
    
    def parse_tool_calls(self, response) -> List[ToolRequest]:
        """Parse tool calls from LLM response"""
        tool_requests = []
        
        if not hasattr(response, 'message') or not response.message:
            return tool_requests
        
        if not hasattr(response.message, 'tool_calls') or not response.message.tool_calls:
            return tool_requests
        
        for tool_call in response.message.tool_calls:
            try:
                tool_name = tool_call.function.name
                
                # Parse arguments
                if isinstance(tool_call.function.arguments, dict):
                    args = tool_call.function.arguments
                elif isinstance(tool_call.function.arguments, str):
                    args = json.loads(tool_call.function.arguments)
                else:
                    args = {}
                
                # Determine tool type
                tool_type = self._determine_tool_type(tool_name)
                
                # Set priority (native tools get higher priority for mixed scenarios)
                priority = 1 if tool_type == ToolType.NATIVE else 0
                
                tool_request = ToolRequest(
                    name=tool_name,
                    args=args,
                    tool_type=tool_type,
                    priority=priority
                )
                
                tool_requests.append(tool_request)
                
            except Exception as e:
                logger.error(f"Error parsing tool call {tool_call}: {e}")
                continue
        
        # Sort by priority (native tools first in mixed scenarios)
        tool_requests.sort(key=lambda x: x.priority, reverse=True)
        
        return tool_requests
    
    def _determine_tool_type(self, tool_name: str) -> ToolType:
        """Determine if a tool is native or custom"""
        if tool_name in NATIVE_TOOLS:
            return ToolType.NATIVE
        else:
            return ToolType.CUSTOM

class UnifiedToolManager:
    """Main coordinator for dual-mode tool execution"""
    
    def __init__(self, client, tool_schemas, execute_tool_func):
        self.client = client
        self.classifier = ToolClassifier()
        self.native_handler = NativeToolHandler(client)
        self.custom_handler = CustomToolHandler(tool_schemas, execute_tool_func)
        self.response_parser = DualModeResponseParser()
        
        # Statistics tracking
        self.stats = {
            "native_tools_executed": 0,
            "custom_tools_executed": 0,
            "mixed_requests": 0,
            "total_requests": 0
        }
    
    def classify_query(self, query: str) -> Tuple[ToolType, List[str], float]:
        """Classify a query to determine tool needs"""
        return self.classifier.classify_query(query)
    
    async def process_request(self, query: str, response) -> List[ToolResponse]:
        """Process a request that may need tools"""
        self.stats["total_requests"] += 1
        
        # Parse tool calls from response
        tool_requests = self.response_parser.parse_tool_calls(response)
        
        if not tool_requests:
            # No tool calls detected, classify query to understand intent
            tool_type, suggested_tools, confidence = self.classify_query(query)
            logger.debug(f"Query classified as {tool_type.value} with confidence {confidence}")
            return []
        
        # Determine if this is a mixed request
        tool_types = set(req.tool_type for req in tool_requests)
        if len(tool_types) > 1:
            self.stats["mixed_requests"] += 1
            logger.info(f"Mixed tool request detected: {[req.name for req in tool_requests]}")
        
        # Execute tools
        responses = []
        for tool_request in tool_requests:
            if tool_request.tool_type == ToolType.NATIVE:
                if self.native_handler.can_handle(tool_request.name):
                    response = await self.native_handler.execute_tool(tool_request)
                    self.stats["native_tools_executed"] += 1
                else:
                    logger.warning(f"Native tool {tool_request.name} not supported")
                    continue
            else:  # CUSTOM
                if self.custom_handler.can_handle(tool_request.name):
                    response = await self.custom_handler.execute_tool(tool_request)
                    self.stats["custom_tools_executed"] += 1
                else:
                    logger.warning(f"Custom tool {tool_request.name} not supported")
                    continue
            
            responses.append(response)
        
        return responses
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get usage statistics"""
        return {
            **self.stats,
            "success_rate": self._calculate_success_rate(),
            "native_tool_ratio": self.stats["native_tools_executed"] / max(1, self.stats["total_requests"]),
            "custom_tool_ratio": self.stats["custom_tools_executed"] / max(1, self.stats["total_requests"])
        }
    
    def _calculate_success_rate(self) -> float:
        """Calculate overall success rate"""
        total_tools = self.stats["native_tools_executed"] + self.stats["custom_tools_executed"]
        if total_tools == 0:
            return 0.0
        # This is a simplified calculation - in practice, you'd track failures too
        return 1.0  # Placeholder

class ToolIntegration:
    """Integration helper for incorporating dual-mode tools into existing code"""
    
    @staticmethod
    def create_unified_tool_list(native_tools: List[str], custom_tools: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Create a unified tool list for LLM consumption"""
        unified_tools = []
        
        # Add native tools (simplified schema)
        for tool_name in native_tools:
            tool_def = {
                "type": "function",
                "function": {
                    "name": tool_name,
                    "description": ToolIntegration._get_native_tool_description(tool_name),
                    "parameters": {
                        "type": "object",
                        "properties": {},
                        "required": []
                    }
                }
            }
            unified_tools.append(tool_def)
        
        # Add custom tools (existing schema)
        for tool_name, schema in custom_tools.items():
            tool_def = {
                "type": "function", 
                "function": {
                    "name": tool_name,
                    "description": schema["description"],
                    "parameters": {
                        "type": "object",
                        "properties": ToolIntegration._convert_custom_tool_properties(tool_name),
                        "required": schema["required"]
                    }
                }
            }
            unified_tools.append(tool_def)
        
        return unified_tools
    
    @staticmethod
    def _get_native_tool_description(tool_name: str) -> str:
        """Get description for native tools"""
        return NATIVE_TOOL_DESCRIPTIONS.get(tool_name, f"Execute {tool_name} function")
    
    @staticmethod
    def _convert_custom_tool_properties(tool_name: str) -> Dict[str, Any]:
        """Convert custom tool properties to OpenAI function format"""
        return CUSTOM_TOOL_PARAMETERS.get(tool_name, {})

# Example usage and testing
if __name__ == "__main__":
    # This would be used for testing the dual-mode system
    pass