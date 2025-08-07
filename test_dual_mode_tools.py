#!/usr/bin/env python3
"""
Comprehensive test suite for the dual-mode tool detection system.

This test suite validates:
1. Tool classification accuracy
2. Native tool handling
3. Custom D&D tool handling
4. Mixed tool scenarios
5. Error handling and fallbacks
6. Performance characteristics
"""

import unittest
import asyncio
import json
import time
from unittest.mock import Mock, patch, AsyncMock
from dual_mode_tools import (
    ToolClassifier, UnifiedToolManager, ToolType, ToolRequest, ToolResponse,
    NativeToolHandler, CustomToolHandler, DualModeResponseParser, ToolIntegration
)

class TestToolClassifier(unittest.TestCase):
    """Test the tool classification system"""
    
    def setUp(self):
        self.classifier = ToolClassifier()
    
    def test_native_tool_classification(self):
        """Test classification of queries requiring native tools"""
        test_cases = [
            ("search for weather in smederevo", ToolType.NATIVE, ["search_web"]),
            ("get current weather in San Francisco", ToolType.NATIVE, ["search_web"]),
            ("find recent news about technology", ToolType.NATIVE, ["search_web"]),
            ("stock price of Apple", ToolType.NATIVE, ["finance"]),
            ("market trends for NASDAQ", ToolType.NATIVE, ["finance"]),
        ]
        
        for query, expected_type, expected_tools in test_cases:
            with self.subTest(query=query):
                tool_type, tools, confidence = self.classifier.classify_query(query)
                self.assertEqual(tool_type, expected_type)
                self.assertTrue(any(tool in expected_tools for tool in tools))
                self.assertGreater(confidence, 0.7)
    
    def test_custom_tool_classification(self):
        """Test classification of queries requiring custom D&D tools"""
        test_cases = [
            ("roll a d20", ToolType.CUSTOM, ["roll_dice"]),
            ("attack with sword", ToolType.CUSTOM, ["roll_attack"]),
            ("make a dexterity saving throw", ToolType.CUSTOM, ["roll_saving_throw"]),
            ("perception check", ToolType.CUSTOM, ["roll_ability_check"]),
            ("tell me about fireball spell", ToolType.CUSTOM, ["get_spell_info"]),
            ("what are goblin stats", ToolType.CUSTOM, ["get_monster_stats"]),
            ("go north", ToolType.CUSTOM, ["go"]),
        ]
        
        for query, expected_type, expected_tools in test_cases:
            with self.subTest(query=query):
                tool_type, tools, confidence = self.classifier.classify_query(query)
                self.assertEqual(tool_type, expected_type)
                self.assertTrue(any(tool in expected_tools for tool in tools))
                self.assertGreater(confidence, 0.6)
    
    def test_mixed_tool_classification(self):
        """Test classification of queries requiring both tool types"""
        test_cases = [
            ("search for D&D rules and roll a dice", ToolType.MIXED),
            ("get weather and roll initiative", ToolType.MIXED),
        ]
        
        for query, expected_type in test_cases:
            with self.subTest(query=query):
                tool_type, tools, confidence = self.classifier.classify_query(query)
                self.assertEqual(tool_type, expected_type)
                self.assertGreater(len(tools), 1)
                self.assertGreater(confidence, 0.8)
    
    def test_no_tool_classification(self):
        """Test classification of queries requiring no tools"""
        test_cases = [
            "tell me a story",
            "hello how are you",
            "what is the meaning of life",
        ]
        
        for query in test_cases:
            with self.subTest(query=query):
                tool_type, tools, confidence = self.classifier.classify_query(query)
                # Should be either NONE or CUSTOM with low confidence
                if tool_type == ToolType.NONE:
                    self.assertLess(confidence, 0.5)
                elif tool_type == ToolType.CUSTOM:
                    self.assertLess(confidence, 0.7)  # Low confidence for general queries

class TestNativeToolHandler(unittest.TestCase):
    """Test the native tool handler"""
    
    def setUp(self):
        self.mock_client = Mock()
        self.handler = NativeToolHandler(self.mock_client)
    
    def test_can_handle_native_tools(self):
        """Test identification of native tools"""
        native_tools = ["search_web", "finance_price_history", "get_url_content"]
        custom_tools = ["roll_dice", "attack", "unknown_tool"]
        
        for tool in native_tools:
            self.assertTrue(self.handler.can_handle(tool))
        
        for tool in custom_tools:
            self.assertFalse(self.handler.can_handle(tool))
    
    async def test_execute_native_tool(self):
        """Test execution of native tools"""
        tool_request = ToolRequest(
            name="search_web",
            args={"query": "weather"},
            tool_type=ToolType.NATIVE
        )
        
        response = await self.handler.execute_tool(tool_request)
        
        self.assertIsInstance(response, ToolResponse)
        self.assertTrue(response.success)
        self.assertEqual(response.tool_type, ToolType.NATIVE)
        self.assertEqual(response.tool_name, "search_web")

class TestCustomToolHandler(unittest.TestCase):
    """Test the custom D&D tool handler"""
    
    def setUp(self):
        self.tool_schemas = {
            "roll_dice": {
                "description": "Roll dice",
                "required": ["sides"],
                "optional": ["count"],
            },
            "roll_attack": {
                "description": "Roll attack",
                "required": ["weapon", "modifier"],
                "optional": ["advantage"],
            }
        }
        
        self.mock_execute_func = Mock()
        self.mock_execute_func.return_value = {"result": "success", "description": "test result"}
        
        self.handler = CustomToolHandler(self.tool_schemas, self.mock_execute_func)
    
    def test_can_handle_custom_tools(self):
        """Test identification of custom tools"""
        custom_tools = ["roll_dice", "roll_attack"]
        native_tools = ["search_web", "finance"]
        
        for tool in custom_tools:
            self.assertTrue(self.handler.can_handle(tool))
        
        for tool in native_tools:
            self.assertFalse(self.handler.can_handle(tool))
    
    async def test_execute_custom_tool(self):
        """Test execution of custom tools"""
        tool_request = ToolRequest(
            name="roll_dice",
            args={"sides": 20, "count": 1},
            tool_type=ToolType.CUSTOM
        )
        
        response = await self.handler.execute_tool(tool_request)
        
        self.assertIsInstance(response, ToolResponse)
        self.assertTrue(response.success)
        self.assertEqual(response.tool_type, ToolType.CUSTOM)
        self.assertEqual(response.tool_name, "roll_dice")
        self.mock_execute_func.assert_called_once_with("roll_dice", {"sides": 20, "count": 1})
    
    async def test_parameter_validation(self):
        """Test parameter validation for custom tools"""
        # Missing required parameter
        tool_request = ToolRequest(
            name="roll_dice",
            args={},  # Missing required 'sides'
            tool_type=ToolType.CUSTOM
        )
        
        response = await self.handler.execute_tool(tool_request)
        
        self.assertFalse(response.success)
        self.assertIn("Missing required parameters", response.error_message)

class TestDualModeResponseParser(unittest.TestCase):
    """Test the response parser for dual-mode tool calls"""
    
    def setUp(self):
        self.parser = DualModeResponseParser()
    
    def test_parse_native_tool_calls(self):
        """Test parsing of native tool calls"""
        # Mock response with native tool call
        mock_tool_call = Mock()
        mock_tool_call.function.name = "search_web"
        mock_tool_call.function.arguments = {"query": "weather"}
        
        mock_response = Mock()
        mock_response.message.tool_calls = [mock_tool_call]
        
        tool_requests = self.parser.parse_tool_calls(mock_response)
        
        self.assertEqual(len(tool_requests), 1)
        self.assertEqual(tool_requests[0].name, "search_web")
        self.assertEqual(tool_requests[0].tool_type, ToolType.NATIVE)
        self.assertEqual(tool_requests[0].args, {"query": "weather"})
    
    def test_parse_custom_tool_calls(self):
        """Test parsing of custom tool calls"""
        # Mock response with custom tool call
        mock_tool_call = Mock()
        mock_tool_call.function.name = "roll_dice"
        mock_tool_call.function.arguments = json.dumps({"sides": 20})
        
        mock_response = Mock()
        mock_response.message.tool_calls = [mock_tool_call]
        
        tool_requests = self.parser.parse_tool_calls(mock_response)
        
        self.assertEqual(len(tool_requests), 1)
        self.assertEqual(tool_requests[0].name, "roll_dice")
        self.assertEqual(tool_requests[0].tool_type, ToolType.CUSTOM)
        self.assertEqual(tool_requests[0].args, {"sides": 20})
    
    def test_parse_mixed_tool_calls(self):
        """Test parsing of mixed tool calls"""
        # Mock response with both native and custom tool calls
        mock_native_call = Mock()
        mock_native_call.function.name = "search_web"
        mock_native_call.function.arguments = {"query": "weather"}
        
        mock_custom_call = Mock()
        mock_custom_call.function.name = "roll_dice"
        mock_custom_call.function.arguments = {"sides": 20}
        
        mock_response = Mock()
        mock_response.message.tool_calls = [mock_native_call, mock_custom_call]
        
        tool_requests = self.parser.parse_tool_calls(mock_response)
        
        self.assertEqual(len(tool_requests), 2)
        # Native tools should have higher priority
        self.assertEqual(tool_requests[0].tool_type, ToolType.NATIVE)
        self.assertEqual(tool_requests[1].tool_type, ToolType.CUSTOM)

class TestUnifiedToolManager(unittest.TestCase):
    """Test the unified tool manager"""
    
    def setUp(self):
        self.mock_client = Mock()
        self.tool_schemas = {
            "roll_dice": {
                "description": "Roll dice",
                "required": ["sides"],
                "optional": ["count"],
            }
        }
        self.mock_execute_func = Mock()
        self.mock_execute_func.return_value = {"result": "success"}
        
        self.manager = UnifiedToolManager(
            self.mock_client, 
            self.tool_schemas, 
            self.mock_execute_func
        )
    
    def test_query_classification(self):
        """Test query classification through manager"""
        tool_type, tools, confidence = self.manager.classify_query("roll a d20")
        self.assertEqual(tool_type, ToolType.CUSTOM)
        self.assertIn("roll_dice", tools)
    
    async def test_process_mixed_request(self):
        """Test processing of mixed requests"""
        # Mock response with mixed tool calls
        mock_native_call = Mock()
        mock_native_call.function.name = "search_web"
        mock_native_call.function.arguments = {"query": "weather"}
        
        mock_custom_call = Mock()
        mock_custom_call.function.name = "roll_dice"
        mock_custom_call.function.arguments = {"sides": 20}
        
        mock_response = Mock()
        mock_response.message.tool_calls = [mock_native_call, mock_custom_call]
        
        responses = await self.manager.process_request("search weather and roll dice", mock_response)
        
        self.assertEqual(len(responses), 2)
        self.assertEqual(self.manager.stats["mixed_requests"], 1)
        self.assertEqual(self.manager.stats["total_requests"], 1)

class TestToolIntegration(unittest.TestCase):
    """Test the tool integration helper"""
    
    def test_create_unified_tool_list(self):
        """Test creation of unified tool list"""
        native_tools = ["search_web", "finance"]
        custom_tools = {
            "roll_dice": {
                "description": "Roll dice",
                "required": ["sides"],
            }
        }
        
        unified_list = ToolIntegration.create_unified_tool_list(native_tools, custom_tools)
        
        self.assertEqual(len(unified_list), 3)  # 2 native + 1 custom
        
        # Check native tool
        native_tool = next(tool for tool in unified_list if tool["function"]["name"] == "search_web")
        self.assertEqual(native_tool["type"], "function")
        self.assertIn("search", native_tool["function"]["description"].lower())
        
        # Check custom tool
        custom_tool = next(tool for tool in unified_list if tool["function"]["name"] == "roll_dice")
        self.assertEqual(custom_tool["type"], "function")
        self.assertEqual(custom_tool["function"]["description"], "Roll dice")

class PerformanceTest(unittest.TestCase):
    """Performance tests for the dual-mode system"""
    
    def setUp(self):
        self.mock_client = Mock()
        self.tool_schemas = {"roll_dice": {"required": ["sides"], "description": "Roll dice"}}
        self.mock_execute_func = Mock()
        self.mock_execute_func.return_value = {"result": "success"}
        
        self.manager = UnifiedToolManager(
            self.mock_client, 
            self.tool_schemas, 
            self.mock_execute_func
        )
    
    def test_classification_performance(self):
        """Test classification performance"""
        classifier = ToolClassifier()
        queries = [
            "roll a d20",
            "search for weather",
            "tell me a story",
            "attack with sword",
            "get stock price"
        ] * 100  # 500 queries total
        
        start_time = time.time()
        for query in queries:
            classifier.classify_query(query)
        end_time = time.time()
        
        avg_time = (end_time - start_time) / len(queries)
        self.assertLess(avg_time, 0.01)  # Should be less than 10ms per classification

class IntegrationTest(unittest.TestCase):
    """Integration tests for the complete dual-mode system"""
    
    def setUp(self):
        # Set up a more realistic environment
        self.mock_client = Mock()
        
        # Real tool schemas (simplified)
        self.tool_schemas = {
            "roll_dice": {
                "description": "Roll dice with specified number of sides",
                "required": ["sides"],
                "optional": ["count"],
            },
            "roll_attack": {
                "description": "Roll attack with weapon and modifiers",
                "required": ["weapon", "modifier"],
                "optional": ["advantage", "damage_die"],
            }
        }
        
        # Mock execute function that returns realistic results
        def mock_execute_tool(tool_name, args):
            if tool_name == "roll_dice":
                sides = args.get("sides", 20)
                count = args.get("count", 1)
                results = [1] * count  # Simplified for testing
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
                    "attack_roll": 15,  # Fixed for testing
                    "damage": 8,
                    "description": f"{weapon} attack: 15 to hit, 8 damage"
                }
            return {"error": "Unknown tool"}
        
        self.manager = UnifiedToolManager(
            self.mock_client, 
            self.tool_schemas, 
            mock_execute_tool
        )
    
    async def test_complete_workflow(self):
        """Test a complete workflow from query to response"""
        # Test D&D tool workflow
        query = "roll a d20 for initiative"
        
        # Mock LLM response
        mock_tool_call = Mock()
        mock_tool_call.function.name = "roll_dice"
        mock_tool_call.function.arguments = {"sides": 20, "count": 1}
        
        mock_response = Mock()
        mock_response.message.tool_calls = [mock_tool_call]
        
        # Process request
        responses = await self.manager.process_request(query, mock_response)
        
        # Validate results
        self.assertEqual(len(responses), 1)
        self.assertTrue(responses[0].success)
        self.assertEqual(responses[0].tool_name, "roll_dice")
        self.assertIn("description", responses[0].result)
    
    def test_statistics_tracking(self):
        """Test that statistics are properly tracked"""
        initial_stats = self.manager.get_statistics()
        self.assertEqual(initial_stats["total_requests"], 0)
        
        # After processing requests, stats should update
        # (This would require actually calling process_request)

def run_all_tests():
    """Run all test suites"""
    # Create test suite
    test_suite = unittest.TestSuite()
    
    # Add test cases
    test_classes = [
        TestToolClassifier,
        TestNativeToolHandler, 
        TestCustomToolHandler,
        TestDualModeResponseParser,
        TestUnifiedToolManager,
        TestToolIntegration,
        PerformanceTest,
        IntegrationTest
    ]
    
    for test_class in test_classes:
        tests = unittest.TestLoader().loadTestsFromTestCase(test_class)
        test_suite.addTests(tests)
    
    # Run tests
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(test_suite)
    
    # Print summary
    print(f"\n{'='*50}")
    print(f"DUAL-MODE TOOL TEST SUMMARY")
    print(f"{'='*50}")
    print(f"Tests run: {result.testsRun}")
    print(f"Failures: {len(result.failures)}")
    print(f"Errors: {len(result.errors)}")
    print(f"Success rate: {((result.testsRun - len(result.failures) - len(result.errors)) / result.testsRun * 100):.1f}%")
    
    if result.failures:
        print(f"\nFAILURES:")
        for test, traceback in result.failures:
            print(f"- {test}: {traceback.split('AssertionError: ')[-1].split('\n')[0]}")
    
    if result.errors:
        print(f"\nERRORS:")
        for test, traceback in result.errors:
            print(f"- {test}: {traceback.split('\n')[-2]}")
    
    return result.wasSuccessful()

if __name__ == "__main__":
    # Run async tests
    import sys
    
    # Check if we need to run async tests
    if len(sys.argv) > 1 and sys.argv[1] == "--async-only":
        # Run only async tests
        async def run_async_tests():
            # Test async functionality
            print("Running async tests...")
            
            # Test NativeToolHandler
            mock_client = Mock()
            handler = NativeToolHandler(mock_client)
            request = ToolRequest("search_web", {"query": "test"}, ToolType.NATIVE)
            response = await handler.execute_tool(request)
            assert response.success
            print("✓ NativeToolHandler async test passed")
            
            # Test CustomToolHandler  
            tool_schemas = {"roll_dice": {"required": ["sides"], "description": "Roll dice"}}
            mock_execute = Mock(return_value={"result": "success"})
            handler = CustomToolHandler(tool_schemas, mock_execute)
            request = ToolRequest("roll_dice", {"sides": 20}, ToolType.CUSTOM)
            response = await handler.execute_tool(request)
            assert response.success
            print("✓ CustomToolHandler async test passed")
            
            print("All async tests passed!")
        
        asyncio.run(run_async_tests())
    else:
        # Run all tests
        success = run_all_tests()
        sys.exit(0 if success else 1)