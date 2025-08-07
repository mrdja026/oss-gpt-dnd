#!/usr/bin/env python3
"""
Demonstration script for the dual-mode tool detection system.

This script shows how the system can intelligently route between:
1. Native oss-gpt tools (search_web, finance)
2. Custom D&D tools (roll_dice, attack, etc.)

Run this to see the classification system in action.
"""

import asyncio
import json
from dual_mode_tools import (
    ToolClassifier, UnifiedToolManager, ToolType, ToolRequest, ToolResponse,
    NativeToolHandler, CustomToolHandler, DualModeResponseParser, ToolIntegration
)

def demo_tool_classification():
    """Demonstrate the tool classification system"""
    print("🔍 DUAL-MODE TOOL CLASSIFICATION DEMO")
    print("="*50)
    
    classifier = ToolClassifier()
    
    test_queries = [
        # Native tool queries
        "search for weather in smederevo",
        "get current stock price of Apple",
        "find recent news about AI",
        "what's the weather like today",
        
        # Custom D&D tool queries  
        "roll a d20",
        "attack with my sword",
        "make a dexterity saving throw",
        "tell me about fireball spell",
        "go north",
        
        # Mixed queries
        "search for D&D rules and roll initiative",
        "get weather and roll a dice",
        
        # Ambiguous queries
        "tell me a story",
        "hello how are you",
    ]
    
    for query in test_queries:
        tool_type, suggested_tools, confidence = classifier.classify_query(query)
        
        # Color coding for output
        if tool_type == ToolType.NATIVE:
            color = "🟦"
        elif tool_type == ToolType.CUSTOM:
            color = "🟨"
        elif tool_type == ToolType.MIXED:
            color = "🟪"
        else:
            color = "⚪"
        
        print(f"{color} Query: '{query}'")
        print(f"   Type: {tool_type.value.upper()}")
        print(f"   Tools: {suggested_tools}")
        print(f"   Confidence: {confidence:.2f}")
        print()

def demo_unified_tool_list():
    """Demonstrate the unified tool list creation"""
    print("🛠️ UNIFIED TOOL LIST DEMO")
    print("="*50)
    
    # Native tools (simplified)
    native_tools = ["search_web", "finance_price_history"]
    
    # Custom tools (from your D&D schema)
    custom_tools = {
        "roll_dice": {
            "description": "Roll dice with specified number of sides",
            "required": ["sides"],
            "optional": ["count"]
        },
        "roll_attack": {
            "description": "Roll attack with weapon and modifiers", 
            "required": ["weapon", "modifier"],
            "optional": ["advantage", "damage_die"]
        }
    }
    
    unified_list = ToolIntegration.create_unified_tool_list(native_tools, custom_tools)
    
    print(f"Created unified tool list with {len(unified_list)} tools:")
    print()
    
    for i, tool in enumerate(unified_list, 1):
        tool_name = tool["function"]["name"]
        tool_desc = tool["function"]["description"]
        tool_params = tool["function"]["parameters"]["required"]
        
        # Determine tool type
        if tool_name in native_tools:
            icon = "⚡"
            type_label = "NATIVE"
        else:
            icon = "🎲"
            type_label = "CUSTOM"
        
        print(f"{i}. {icon} {tool_name} ({type_label})")
        print(f"   Description: {tool_desc}")
        print(f"   Required params: {tool_params}")
        print()

async def demo_tool_execution():
    """Demonstrate tool execution with the dual-mode system"""
    print("⚙️ DUAL-MODE TOOL EXECUTION DEMO")
    print("="*50)
    
    # Mock implementations
    class MockClient:
        pass
    
    def mock_execute_tool(tool_name, args):
        """Mock D&D tool execution"""
        if tool_name == "roll_dice":
            sides = args.get("sides", 20)
            count = args.get("count", 1) 
            results = [15]  # Fixed result for demo
            return {
                "results": results,
                "total": sum(results),
                "description": f"Rolled {count}d{sides}: {results} = {sum(results)}"
            }
        elif tool_name == "roll_attack":
            weapon = args.get("weapon", "sword")
            modifier = args.get("modifier", 0)
            return {
                "weapon": weapon,
                "attack_roll": 18,
                "damage": 12,
                "description": f"{weapon} attack: rolled 15 + {modifier} = 18 to hit, 12 damage"
            }
        return {"error": "Unknown tool"}
    
    # Set up the system
    mock_client = MockClient()
    tool_schemas = {
        "roll_dice": {"required": ["sides"], "description": "Roll dice"},
        "roll_attack": {"required": ["weapon", "modifier"], "description": "Roll attack"}
    }
    
    manager = UnifiedToolManager(mock_client, tool_schemas, mock_execute_tool)
    
    # Test native tool execution
    print("Testing NATIVE tool execution:")
    native_handler = NativeToolHandler(mock_client)
    native_request = ToolRequest("search_web", {"query": "weather"}, ToolType.NATIVE)
    native_response = await native_handler.execute_tool(native_request)
    
    print(f"✓ {native_response.tool_name}: {native_response.success}")
    print(f"  Result: {native_response.result}")
    print(f"  Execution time: {native_response.execution_time:.3f}s")
    print()
    
    # Test custom tool execution
    print("Testing CUSTOM tool execution:")
    custom_handler = CustomToolHandler(tool_schemas, mock_execute_tool)
    custom_request = ToolRequest("roll_dice", {"sides": 20}, ToolType.CUSTOM)
    custom_response = await custom_handler.execute_tool(custom_request)
    
    print(f"✓ {custom_response.tool_name}: {custom_response.success}")
    print(f"  Result: {custom_response.result}")
    print(f"  Execution time: {custom_response.execution_time:.3f}s")
    print()
    
    # Test manager statistics
    print("Manager Statistics:")
    stats = manager.get_statistics()
    for key, value in stats.items():
        print(f"  {key}: {value}")

def demo_response_parsing():
    """Demonstrate response parsing for different tool call formats"""
    print("📝 RESPONSE PARSING DEMO")
    print("="*50)
    
    parser = DualModeResponseParser()
    
    # Mock response scenarios
    scenarios = [
        {
            "name": "Native tool call",
            "tool_calls": [{"name": "search_web", "args": {"query": "weather"}}]
        },
        {
            "name": "Custom tool call", 
            "tool_calls": [{"name": "roll_dice", "args": {"sides": 20}}]
        },
        {
            "name": "Mixed tool calls",
            "tool_calls": [
                {"name": "search_web", "args": {"query": "D&D rules"}},
                {"name": "roll_dice", "args": {"sides": 20}}
            ]
        }
    ]
    
    for scenario in scenarios:
        print(f"Scenario: {scenario['name']}")
        
        # Create mock response
        class MockResponse:
            def __init__(self, tool_calls):
                self.message = MockMessage(tool_calls)
        
        class MockMessage:
            def __init__(self, tool_calls):
                self.tool_calls = [MockToolCall(tc["name"], tc["args"]) for tc in tool_calls]
        
        class MockToolCall:
            def __init__(self, name, args):
                self.function = MockFunction(name, args)
        
        class MockFunction:
            def __init__(self, name, args):
                self.name = name
                self.arguments = args
        
        mock_response = MockResponse(scenario["tool_calls"])
        tool_requests = parser.parse_tool_calls(mock_response)
        
        print(f"  Parsed {len(tool_requests)} tool requests:")
        for req in tool_requests:
            print(f"    - {req.name} ({req.tool_type.value}): {req.args}")
        print()

def demo_performance_characteristics():
    """Demonstrate performance characteristics of the system"""
    print("⚡ PERFORMANCE CHARACTERISTICS DEMO") 
    print("="*50)
    
    import time
    
    classifier = ToolClassifier()
    
    # Test classification speed
    test_queries = [
        "roll a d20",
        "search for weather", 
        "attack with sword",
        "get stock prices",
        "tell me a story"
    ] * 100  # 500 total queries
    
    print(f"Testing classification speed with {len(test_queries)} queries...")
    
    start_time = time.time()
    classifications = [classifier.classify_query(query) for query in test_queries]
    end_time = time.time()
    
    total_time = end_time - start_time
    avg_time = total_time / len(test_queries)
    
    print(f"Total time: {total_time:.3f}s")
    print(f"Average time per query: {avg_time*1000:.2f}ms")
    print(f"Queries per second: {len(test_queries)/total_time:.0f}")
    
    # Analyze classification results
    native_count = sum(1 for c in classifications if c[0] == ToolType.NATIVE)
    custom_count = sum(1 for c in classifications if c[0] == ToolType.CUSTOM)
    mixed_count = sum(1 for c in classifications if c[0] == ToolType.MIXED)
    none_count = sum(1 for c in classifications if c[0] == ToolType.NONE)
    
    print(f"\nClassification breakdown:")
    print(f"  Native: {native_count} ({native_count/len(classifications)*100:.1f}%)")
    print(f"  Custom: {custom_count} ({custom_count/len(classifications)*100:.1f}%)")
    print(f"  Mixed: {mixed_count} ({mixed_count/len(classifications)*100:.1f}%)")
    print(f"  None: {none_count} ({none_count/len(classifications)*100:.1f}%)")
    
    # Test memory usage (simplified)
    import sys
    import gc
    
    gc.collect()
    memory_before = sys.getsizeof(classifier)
    
    # Create many classifiers to test memory scaling
    classifiers = [ToolClassifier() for _ in range(100)]
    memory_after = sum(sys.getsizeof(c) for c in classifiers)
    
    print(f"\nMemory characteristics:")
    print(f"  Single classifier: {memory_before} bytes")
    print(f"  100 classifiers: {memory_after} bytes") 
    print(f"  Memory per classifier: {memory_after/100:.0f} bytes")

async def main():
    """Run all demonstrations"""
    print("🎮 DUAL-MODE TOOL DETECTION SYSTEM DEMO")
    print("🎯 Combining oss-gpt native tools with custom D&D tools")
    print("="*60)
    print()
    
    # Run all demos
    demo_tool_classification()
    print()
    
    demo_unified_tool_list()
    print()
    
    await demo_tool_execution()
    print()
    
    demo_response_parsing()
    print()
    
    demo_performance_characteristics()
    print()
    
    print("✅ ALL DEMONSTRATIONS COMPLETED!")
    print()
    print("🚀 SYSTEM READY FOR INTEGRATION!")
    print("   Your D&D assistant can now use both:")
    print("   ⚡ Native tools: search_web, finance")
    print("   🎲 Custom tools: roll_dice, attack, spells, etc.")
    print()
    print("💡 Example queries that now work:")
    print("   • 'search for weather in Smederevo' → uses search_web")
    print("   • 'roll a d20 for initiative' → uses roll_dice")
    print("   • 'get Apple stock price and roll attack' → uses both!")

if __name__ == "__main__":
    asyncio.run(main())