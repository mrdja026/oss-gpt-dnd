import json
import random
import logging
import re
import time
import sys
import os
import gc
import psutil
from ollama import Client
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import threading
from collections import deque
import asyncio

# Import our dual-mode tool system
from dual_mode_tools import (
    UnifiedToolManager, ToolType, ToolRequest, ToolResponse,
    ToolClassifier, NativeToolHandler, CustomToolHandler,
    DualModeResponseParser, ToolIntegration
)

# Performance environment variables for optimal Ollama performance
os.environ["OLLAMA_FLASH_ATTENTION"] = "1"
os.environ["OLLAMA_KV_CACHE_TYPE"] = "q8_0"  # 8-bit cache quantization
os.environ["OLLAMA_NUM_THREADS"] = "8"
os.environ["OLLAMA_MAX_LOADED_MODELS"] = "1"
os.environ["OLLAMA_NUM_PARALLEL"] = "1"

# Set up logging with Windows-safe encoding
def setup_safe_logging():
    """Set up logging that works on Windows with Unicode"""
    import sys
    
    # Use utf-8 for file, ascii with replace for console on Windows
    handlers = [
        logging.FileHandler("dnd_debug.log", encoding='utf-8')
    ]
    
    # Only add console handler with safe encoding
    if sys.platform.startswith('win'):
        import io
        console_handler = logging.StreamHandler()
        console_handler.stream = io.TextIOWrapper(
            sys.stderr.buffer, encoding='ascii', errors='replace'
        )
        handlers.append(console_handler)
    else:
        handlers.append(logging.StreamHandler())
    
    logging.basicConfig(
        level=logging.WARNING,
        format="%(asctime)s [%(levelname)s] %(message)s",
        handlers=handlers
    )

setup_safe_logging()
logger = logging.getLogger(__name__)

# Function to safely print Unicode on Windows
def safe_print(text, prefix="", end="\n", flush=False):
    """Print text safely on Windows by replacing problematic Unicode characters"""
    if isinstance(text, str):
        # Replace common problematic Unicode characters
        safe_text = text.replace('\u2192', '->').replace('\u202f', ' ').replace('\u2013', '-').replace('\u2014', '--')
        # Replace any other non-ASCII characters that might cause issues
        safe_text = safe_text.encode('ascii', errors='replace').decode('ascii')
        print(f"{prefix}{safe_text}", end=end, flush=flush)
    else:
        print(f"{prefix}{text}", end=end, flush=flush)

# Animated spinner class for showing model thinking
class Spinner:
    def __init__(self, message="🤔 Thinking", chars="⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏"):
        self.message = message
        self.chars = chars
        self.running = False
        self.thread = None
        self._stop_event = threading.Event()
        
    def _animate(self):
        """Animation loop running in separate thread"""
        i = 0
        while not self._stop_event.is_set():
            char = self.chars[i % len(self.chars)]
            print(f"\r{self.message} {char}", end="", flush=True)
            time.sleep(0.1)
            i += 1
    
    def start(self):
        """Start the spinner animation"""
        if not self.running:
            self.running = True
            self._stop_event.clear()
            self.thread = threading.Thread(target=self._animate, daemon=True)
            self.thread.start()
    
    def stop(self, clear_line=True):
        """Stop the spinner animation"""
        if self.running:
            self.running = False
            self._stop_event.set()
            if self.thread:
                self.thread.join(timeout=0.2)
            if clear_line:
                print("\r" + " " * (len(self.message) + 10) + "\r", end="", flush=True)

# Performance monitoring and streaming class
class PerformanceMonitor:
    def __init__(self):
        self.reset_metrics()
        self.spinner = Spinner("🤔 Thinking")
        
    def reset_metrics(self):
        self.start_time = None
        self.first_token_time = None
        self.last_token_time = None
        self.token_count = 0
        self.char_count = 0
        self.tokens_buffer = deque(maxlen=10)  # For rolling average
        
    def start_timing(self):
        self.reset_metrics()
        self.start_time = time.time()
        self.spinner.start()
        
    def first_token_received(self):
        if self.first_token_time is None:
            self.spinner.stop(clear_line=True)
            self.first_token_time = time.time()
            ttft = self.first_token_time - self.start_time
            print(f"⚡ First token in {ttft:.2f}s | Streaming: ", end="", flush=True)
    
    def token_received(self, content):
        current_time = time.time()
        # Count all content, not just non-whitespace
        if content:  
            self.token_count += 1
            self.char_count += len(content)
            self.tokens_buffer.append(current_time)
            
            # Calculate tokens per second (rolling average)
            if len(self.tokens_buffer) > 1:
                time_span = self.tokens_buffer[-1] - self.tokens_buffer[0]
                if time_span > 0:
                    tps = (len(self.tokens_buffer) - 1) / time_span
                    print(f"[{tps:.1f}t/s]", end="", flush=True)
        
        self.last_token_time = current_time
        print(content, end="", flush=True)
    
    def finish_timing(self):
        # Ensure spinner is stopped in case of errors
        self.spinner.stop(clear_line=True)
        
        end_time = time.time()
        total_time = end_time - self.start_time
        
        if self.token_count > 0:
            avg_tps = self.token_count / (self.last_token_time - self.first_token_time) if self.first_token_time else 0
            ttft = self.first_token_time - self.start_time if self.first_token_time else total_time
            
            print(f"\n📊 Performance: {total_time:.2f}s total | {self.token_count} tokens | {avg_tps:.1f} tok/s avg | TTFT: {ttft:.2f}s")
        else:
            print(f"\n⏱️ Response time: {total_time:.2f}s (no tokens detected)")
        
        return {
            "total_time": total_time,
            "token_count": self.token_count,
            "tokens_per_second": avg_tps if self.token_count > 0 else 0,
            "time_to_first_token": ttft if self.first_token_time else total_time
        }

# Performance-optimized Ollama client class
class PerformanceOptimizedClient:
    def __init__(self, model_name):
        self.client = Client()
        self.model_name = model_name
        self.preload_model()
        
    def preload_model(self):
        """Preload and keep model in memory for faster responses"""
        try:
            self.client.chat(
                model=self.model_name,
                messages=[{"role": "system", "content": "Ready"}],
                options={
                    "num_ctx": 4096, 
                    "keep_alive": -1,  # Keep loaded indefinitely
                    "num_predict": 10
                }
            )
            print("✓ Model preloaded and cached for optimal performance")
        except Exception as e:
            print(f"⚠ Preload warning: {e}")
    
    def fast_chat(self, messages, stream=False, monitor=None):
        """Optimized chat with performance monitoring and streaming support"""
        try:
            # Use only recent context to reduce processing time
            recent_messages = messages[-5:] if len(messages) > 5 else messages
            
            if monitor:
                print(f"📋 Context: {len(recent_messages)} messages | Model: {self.model_name}")
            
            return self.client.chat(
                model=self.model_name,
                messages=recent_messages,
                stream=stream,
                options={
                    "num_ctx": 8192,  # Optimal context size
                    "temperature": 0.7,
                    "num_predict": 256,  # Limit response length for speed
                    "top_p": 0.9,
                    "keep_alive": -1,  # Keep model loaded
                    "stop": ["\n\n\n"],  # Early stopping
                    "repeat_penalty": 1.1
                }
            )
        except Exception as e:
            if monitor:
                monitor.spinner.stop(clear_line=True)
                print(f"❌ Error: {str(e)}")
            return {"error": str(e)}
    
    def fast_chat_streaming(self, messages, monitor=None, enable_tools=True):
        """Streaming chat with readable output and optional tool support"""
        try:
            if monitor:
                monitor.start_timing()
            
            response_content = ""
            first_token = True
            tool_calls = []
            readable_streamer = ReadableStreamer()
            
            # Use only recent context to reduce processing time
            recent_messages = messages[-5:] if len(messages) > 5 else messages
            
            if monitor:
                tool_status = "enabled" if enable_tools else "disabled"
                print(f"📋 Context: {len(recent_messages)} messages | Tools: {tool_status}")
            
            # Optimized options based on tool usage
            chat_options = {
                "num_ctx": 6144 if enable_tools else 4096,  # Smaller context for text-only
                "temperature": 0.8,
                "num_predict": 200 if enable_tools else 150,  # Shorter for faster responses
                "top_p": 0.85,
                "keep_alive": -1,
                "repeat_penalty": 1.05,  # Lighter penalty for speed
            }
            
            # Only add tools if needed
            chat_kwargs = {
                "model": self.model_name,
                "messages": recent_messages,
                "stream": True,
                "options": chat_options
            }
            
            if enable_tools:
                chat_kwargs["tools"] = create_ollama_tools()
            
            for chunk in self.client.chat(**chat_kwargs):
                if hasattr(chunk, 'message') and chunk.message:
                    if hasattr(chunk.message, 'content') and chunk.message.content:
                        content = chunk.message.content
                        
                        if first_token and monitor:
                            monitor.first_token_received()
                            first_token = False
                        
                        # Use readable streaming for better output
                        readable_output = readable_streamer.add_content(content)
                        if readable_output:
                            if monitor:
                                monitor.token_received(readable_output)
                            else:
                                print(readable_output, end="", flush=True)
                        
                        response_content += content
                    
                    # Check for tool calls (only if tools enabled)
                    if enable_tools and hasattr(chunk.message, 'tool_calls') and chunk.message.tool_calls:
                        tool_calls.extend(chunk.message.tool_calls)
            
            # Flush any remaining buffered content
            remaining = readable_streamer.flush_remaining()
            if remaining:
                if monitor:
                    monitor.token_received(remaining)
                else:
                    print(remaining, end="", flush=True)
            
            # Create a response object that mimics the non-streaming response
            class MockMessage:
                def __init__(self, content, tool_calls=None):
                    self.content = content
                    self.tool_calls = tool_calls or []
            
            class MockResponse:
                def __init__(self, message):
                    self.message = message
            
            if monitor:
                perf_stats = monitor.finish_timing()
            
            return MockResponse(MockMessage(response_content, tool_calls))
            
        except Exception as e:
            if monitor:
                monitor.spinner.stop(clear_line=True)
                print(f"\n❌ Streaming error: {str(e)}")
            return {"error": str(e)}

# 1. Initialize optimized Ollama client
model_name = "gpt-oss:20b"
client = PerformanceOptimizedClient(model_name)

# 2. Define tool schemas and tool list
tool_schemas = {
    "roll_dice": {
        "description": "Roll dice with specified number of sides",
        "required": ["sides"],
        "optional": ["count"],
        "example": {"tool": "roll_dice", "args": {"sides": 20, "count": 1}}
    },
    "roll_attack": {
        "description": "Roll attack with weapon and modifiers",
        "required": ["weapon", "modifier"],
        "optional": ["advantage", "damage_die"],
        "example": {"tool": "roll_attack", "args": {"weapon": "sword", "modifier": 5, "damage_die": "1d8+3", "advantage": False}}
    },
    "roll_saving_throw": {
        "description": "Roll saving throw against DC",
        "required": ["ability", "modifier", "dc"],
        "optional": ["advantage"],
        "example": {"tool": "roll_saving_throw", "args": {"ability": "dexterity", "modifier": 3, "dc": 15, "advantage": False}}
    },
    "roll_ability_check": {
        "description": "Roll ability or skill check",
        "required": ["ability", "modifier"],
        "optional": ["dc", "advantage"],
        "example": {"tool": "roll_ability_check", "args": {"ability": "perception", "modifier": 4, "dc": 12, "advantage": False}}
    },
    "roll_initiative": {
        "description": "Roll initiative for combat order",
        "required": ["modifier"],
        "optional": ["character_name"],
        "example": {"tool": "roll_initiative", "args": {"modifier": 2, "character_name": "Thorin"}}
    },
    "get_spell_info": {
        "description": "Get spell details and effects",
        "required": ["spell_name"],
        "optional": ["level"],
        "example": {"tool": "get_spell_info", "args": {"spell_name": "fireball", "level": 3}}
    },
    "get_monster_stats": {
        "description": "Get monster statistics",
        "required": ["monster"],
        "optional": ["challenge_rating"],
        "example": {"tool": "get_monster_stats", "args": {"monster": "goblin", "challenge_rating": 1}}
    },
    "go": {
        "description": "Move in a direction and experience a short adventure story",
        "required": ["direction"],
        "optional": [],
        "example": {"tool": "go", "args": {"direction": "north"}}
    }
}

built_in_tools = [
    "search_web",
    "get_url_content", 
    "finance_price_history",
    "finance_company_financials"
    # add any other known built-in tool names here
]
custom_tools = list(tool_schemas.keys())
all_tools = built_in_tools + custom_tools

# 3. Create unified tool list using dual-mode system
def create_ollama_tools():
    """Create unified tool list including both native and custom tools"""
    return ToolIntegration.create_unified_tool_list(built_in_tools, tool_schemas)

# Legacy function for backward compatibility
def create_ollama_tools_legacy():
    """Convert our D&D tool schemas to Ollama native format (legacy)"""
    ollama_tools = []
    for tool_name, schema in tool_schemas.items():
        tool_def = {
            "type": "function", 
            "function": {
                "name": tool_name,
                "description": schema["description"],
                "parameters": {
                    "type": "object",
                    "properties": {},
                    "required": schema["required"]
                }
            }
        }
        
        # Add parameter definitions (simplified for this example)
        if tool_name == "roll_dice":
            tool_def["function"]["parameters"]["properties"] = {
                "sides": {"type": "integer", "description": "Number of sides on the dice"},
                "count": {"type": "integer", "description": "Number of dice to roll", "default": 1}
            }
        elif tool_name == "roll_attack":
            tool_def["function"]["parameters"]["properties"] = {
                "weapon": {"type": "string", "description": "Weapon type"},
                "modifier": {"type": "integer", "description": "Attack modifier"},
                "damage_die": {"type": "string", "description": "Damage dice (e.g., 1d8+3)", "default": "1d6"},
                "advantage": {"type": "boolean", "description": "Roll with advantage", "default": False}
            }
        elif tool_name == "go":
            tool_def["function"]["parameters"]["properties"] = {
                "direction": {"type": "string", "description": "Direction to move", "enum": ["left", "right", "up", "down", "north", "south", "east", "west"]}
            }
        # Add other tools similarly...
        
        ollama_tools.append(tool_def)
    return ollama_tools

# Simplified, performance-focused system messages
messages = [
    {
        "role": "system",
        "content": "You are Eldran the Loremaster, a D&D assistant with access to both D&D mechanics tools and real-world information tools. Use D&D tools (roll_dice, attack, etc.) for game mechanics and dice rolls. Use search_web for current information like weather, news, or real-world facts. Use finance tools for market/economic data. Be concise, engaging, and choose the right tool for each task. When you see a 'go' tool result, tell an immersive short adventure story based on the direction, setting, mood, and theme provided. Make the story vivid, engaging, and about 2-3 sentences long."
    }
]

# 4. Tool validation and execution functions
def validate_tool_parameters(tool_name, args):
    """Validate tool parameters and return validation result"""
    if tool_name not in tool_schemas:
        return False, f"Unknown tool: {tool_name}"
    
    schema = tool_schemas[tool_name]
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

def execute_tool(tool_name, args):
    """Execute the specified tool with given arguments"""
    if tool_name == "roll_dice":
        sides = int(args.get("sides", 20))
        count = int(args.get("count", 1))
        results = [random.randint(1, sides) for _ in range(count)]
        total = sum(results)
        result_str = f"Rolled {count}d{sides}: {results} = {total}" if count > 1 else f"Rolled d{sides}: {results[0]}"
        return {"results": results, "total": total, "description": result_str}
    
    elif tool_name == "roll_attack":
        weapon = args.get("weapon", "weapon")
        modifier = int(args.get("modifier", 0))
        advantage = args.get("advantage", False)
        damage_die = args.get("damage_die", "1d6")
        
        # Roll attack (d20 + modifier)
        if advantage:
            rolls = [random.randint(1, 20), random.randint(1, 20)]
            attack_roll = max(rolls) + modifier
            roll_desc = f"rolled {rolls} (advantage), took {max(rolls)} + {modifier}"
        else:
            roll = random.randint(1, 20)
            attack_roll = roll + modifier
            roll_desc = f"rolled {roll} + {modifier}"
        
        # Parse and roll damage
        damage_total = 0
        if damage_die:
            # Simple parser for XdY+Z format
            import re
            match = re.match(r'(\d+)d(\d+)(?:\+(\d+))?', damage_die)
            if match:
                dice_count, die_size, bonus = match.groups()
                dice_count, die_size = int(dice_count), int(die_size)
                bonus = int(bonus) if bonus else 0
                damage_rolls = [random.randint(1, die_size) for _ in range(dice_count)]
                damage_total = sum(damage_rolls) + bonus
        
        return {
            "weapon": weapon,
            "attack_roll": attack_roll,
            "damage": damage_total,
            "description": f"{weapon.title()} attack: {roll_desc} = {attack_roll} to hit, {damage_total} damage"
        }
    
    elif tool_name == "roll_saving_throw":
        ability = args.get("ability", "dexterity")
        modifier = int(args.get("modifier", 0))
        dc = int(args.get("dc", 15))
        advantage = args.get("advantage", False)
        
        if advantage:
            rolls = [random.randint(1, 20), random.randint(1, 20)]
            roll = max(rolls)
            roll_desc = f"rolled {rolls} (advantage), took {roll}"
        else:
            roll = random.randint(1, 20)
            roll_desc = f"rolled {roll}"
        
        total = roll + modifier
        success = total >= dc
        
        return {
            "ability": ability,
            "roll": total,
            "dc": dc,
            "success": success,
            "description": f"{ability.title()} save: {roll_desc} + {modifier} = {total} vs DC {dc} ({'SUCCESS' if success else 'FAILURE'})"
        }
    
    elif tool_name == "roll_ability_check":
        ability = args.get("ability", "perception")
        modifier = int(args.get("modifier", 0))
        dc = args.get("dc")
        advantage = args.get("advantage", False)
        
        if advantage:
            rolls = [random.randint(1, 20), random.randint(1, 20)]
            roll = max(rolls)
            roll_desc = f"rolled {rolls} (advantage), took {roll}"
        else:
            roll = random.randint(1, 20)
            roll_desc = f"rolled {roll}"
        
        total = roll + modifier
        result = {"ability": ability, "roll": total, "description": f"{ability.title()} check: {roll_desc} + {modifier} = {total}"}
        
        if dc:
            dc = int(dc)
            success = total >= dc
            result["dc"] = dc
            result["success"] = success
            result["description"] += f" vs DC {dc} ({'SUCCESS' if success else 'FAILURE'})"
        
        return result
    
    elif tool_name == "roll_initiative":
        modifier = int(args.get("modifier", 0))
        character_name = args.get("character_name", "Character")
        
        roll = random.randint(1, 20)
        total = roll + modifier
        
        return {
            "character": character_name,
            "initiative": total,
            "description": f"{character_name} initiative: rolled {roll} + {modifier} = {total}"
        }
    
    elif tool_name == "get_spell_info":
        spell_name = args.get("spell_name", "unknown")
        level = args.get("level", "unknown")
        
        # Basic spell database (expand this!)
        spells = {
            "fireball": {"level": 3, "damage": "8d6", "range": "150 feet", "area": "20-foot radius"},
            "magic_missile": {"level": 1, "damage": "1d4+1 per missile", "range": "120 feet", "missiles": 3},
            "cure_wounds": {"level": 1, "healing": "1d8+modifier", "range": "Touch", "type": "healing"},
            "shield": {"level": 1, "ac_bonus": "+5", "duration": "1 round", "type": "reaction"}
        }
        
        spell_data = spells.get(spell_name.lower(), {
            "level": level, 
            "description": f"Unknown spell: {spell_name}",
            "note": "Spell not in database"
        })
        spell_data["name"] = spell_name.title()
        
        return spell_data
    
    elif tool_name == "get_monster_stats":
        monster = args.get("monster", "Goblin")
        cr = args.get("challenge_rating", 1)
        
        # Basic monster database (expand this!)
        monsters = {
            "goblin": {"hp": 7, "ac": 15, "cr": 0.25, "attacks": ["scimitar", "shortbow"]},
            "orc": {"hp": 15, "ac": 13, "cr": 0.5, "attacks": ["greataxe", "javelin"]},
            "dragon": {"hp": 256, "ac": 19, "cr": 13, "attacks": ["bite", "claw", "breath_weapon"]},
            "skeleton": {"hp": 13, "ac": 13, "cr": 0.25, "attacks": ["shortsword", "shortbow"]}
        }
        
        stats = monsters.get(monster.lower(), {
            "hp": 10, "ac": 12, "cr": cr, "attacks": ["basic_attack"],
            "note": f"Unknown monster: {monster}"
        })
        stats["name"] = monster.title()
        
        return stats
    
    elif tool_name == "go":
        direction = args.get("direction", "forward").lower()
        
        # Generate story context hints for the LLM to use
        def get_story_context(direction):
            """Generate story context hints for LLM story generation"""
            contexts = {
                "left": {
                    "settings": ["shadowy corridor with ancient runes", "moonlit grove with silver trees", "misty cavern with crystals", "forgotten temple ruins", "dark forest path"],
                    "mood": "mysterious",
                    "themes": ["ancient magic", "hidden secrets", "forgotten lore", "mysterious whispers"]
                },
                "right": {
                    "settings": ["sun-dappled meadow", "stone bridge over brook", "peaceful garden", "welcoming village", "flower-lined pathway"],
                    "mood": "peaceful",
                    "themes": ["tranquility", "warm welcome", "natural beauty", "safe haven"]
                },
                "up": {
                    "settings": ["winding mountain trail", "tower's upper chamber", "tree canopy", "cliff overlook", "floating platform"],
                    "mood": "elevated",
                    "themes": ["breathtaking views", "celestial knowledge", "soaring heights", "elevated perspective"]
                },
                "down": {
                    "settings": ["underground library", "natural hot springs", "dwarven hall", "crystal cave", "subterranean chamber"],
                    "mood": "deep",
                    "themes": ["ancient knowledge", "hidden treasures", "earth's mysteries", "forgotten civilizations"]
                },
                "north": {
                    "settings": ["frozen tundra with aurora lights", "ancient stone circle", "windswept mountain peak", "icy cavern entrance", "snow-covered forest"],
                    "mood": "cold",
                    "themes": ["harsh wilderness", "ancient power", "elemental forces", "survival challenges"]
                },
                "south": {
                    "settings": ["warm desert oasis", "tropical jungle clearing", "sun-baked canyon", "volcanic hot springs", "sandy beach cove"],
                    "mood": "warm",
                    "themes": ["blazing heat", "exotic creatures", "hidden treasures", "lush abundance"]
                },
                "east": {
                    "settings": ["sunrise temple", "eastern watchtower", "dawn-lit meadow", "oriental palace gardens", "monastery on hilltop"],
                    "mood": "enlightening",
                    "themes": ["new beginnings", "wisdom", "spiritual awakening", "ancient traditions"]
                },
                "west": {
                    "settings": ["sunset cliffs", "western frontier town", "twilight forest", "abandoned mining camp", "windmill on prairie"],
                    "mood": "nostalgic",
                    "themes": ["endings and reflections", "frontier spirit", "forgotten memories", "wild independence"]
                }
            }
            return contexts.get(direction, contexts["left"])
        
        context = get_story_context(direction)
        setting = random.choice(context["settings"])
        theme = random.choice(context["themes"])
        
        return {
            "direction": direction,
            "setting": setting,
            "mood": context["mood"],
            "theme": theme,
            "description": f"You decide to go {direction}. The path leads to {setting}.",
            "story_prompt": f"Generate a short adventure story about going {direction} to {setting} with themes of {theme} and a {context['mood']} mood."
        }
    
    return {"error": f"Tool {tool_name} not implemented yet"}

# Initialize dual-mode tool manager (after tool_schemas and execute_tool are defined)
unified_tool_manager = UnifiedToolManager(client.client, tool_schemas, execute_tool)

# Smart tool detection function using dual-mode classification
def needs_tools(user_input):
    """Determine if request needs any tools (native or custom) based on content"""
    # Use our dual-mode classifier to determine if tools are needed
    tool_type, suggested_tools, confidence = unified_tool_manager.classify_query(user_input)
    
    # Return True if any tools are suggested with reasonable confidence
    if tool_type != ToolType.NONE and confidence > 0.5:
        return True
    
    # Fallback: Check for common tool-related keywords
    tool_keywords = [
        # D&D tools
        "roll", "dice", "d20", "d6", "d8", "d10", "d12", "attack", "save", 
        "saving", "throw", "spell", "monster", "initiative", "damage",
        "advantage", "disadvantage", "check", "ability", "go", "move",
        "left", "right", "up", "down", "direction", "travel",
        # Native tools
        "search", "web", "google", "find", "look up", "weather", "news", 
        "current", "stock", "price", "market", "finance", "company"
    ]
    input_lower = user_input.lower()
    return any(keyword in input_lower for keyword in tool_keywords)

# Text buffering for readable streaming
class ReadableStreamer:
    def __init__(self):
        self.buffer = ""
        self.last_flush = time.time()
        
    def add_content(self, content):
        """Add content and return what should be displayed now"""
        self.buffer += content
        
        # Flush on sentence endings or every 0.1 seconds
        current_time = time.time()
        should_flush = (
            content.endswith(('.', '!', '?', '\n')) or
            content.endswith(' ') and len(self.buffer) > 15 or
            current_time - self.last_flush > 0.1
        )
        
        if should_flush:
            output = self.buffer
            self.buffer = ""
            self.last_flush = current_time
            return output
        return ""
    
    def flush_remaining(self):
        """Get any remaining buffered content"""
        output = self.buffer
        self.buffer = ""
        return output

# Memory management functions
def cleanup_memory():
    """Periodic memory cleanup for optimal performance"""
    gc.collect()

def manage_conversation_memory(messages, max_history=10):
    """Keep only recent conversation to reduce context processing"""
    if len(messages) > max_history:
        # Keep system message + recent exchanges  
        system_msgs = [msg for msg in messages if msg.get('role') == 'system']
        recent_msgs = messages[-(max_history-len(system_msgs)):]
        return system_msgs + recent_msgs
    return messages

# Initialize performance monitor
performance_monitor = PerformanceMonitor()

print("🎲 Ultra-Fast D&D Assistant Ready! Type 'exit' to quit.")
print("⚡ Features: Smart tool detection, readable streaming, optimized performance")
print("💡 D&D commands (roll, dice, attack, etc.) get full metrics. Stories stream naturally.\n")
logger.info("Optimized session started.")

while True:
    user_input = input("Player: ").strip()
      # Pre-check: if user input is JSON tool call, handle directly
    try:
        payload = json.loads(user_input)
        tool_name = payload.get("tool")
        args = payload.get("args", {})
        if tool_name in tool_schemas:
            # Validate and execute
            valid, error = validate_tool_parameters(tool_name, args)
            if not valid:
                print(f"[Tool Error] {error}")
            else:
                result = execute_tool(tool_name, args)
                print(f"[{tool_name} result] {result}")
                messages.append({
                    "role": "tool",
                    "name": tool_name,
                    "content": json.dumps(result)
                })
            continue  # skip sending to model
    except json.JSONDecodeError:
        pass  # not JSON, proceed normally
    if user_input.lower() in ("exit", "quit"):
        logger.info("User exited session.")
        break
    if user_input.lower() == "help":
        print("Available tools:")
        for t in built_in_tools:
            print(f" - {t}")
        print("\nD&D Custom tools:")
        for tool_name, schema in tool_schemas.items():
            print(f" - {tool_name}: {schema['description']}")
            if tool_name == "go":
                print(f"   Directions: left, right, up, down")
                print(f"   Note: Each direction tells a unique adventure story!")
            print(f"   Example: {json.dumps(schema['example'])}")
        continue

    messages.append({"role": "user", "content": user_input})
    
    # Apply memory management
    messages = manage_conversation_memory(messages)
    
    # Debug: Print message count and last few messages for troubleshooting
    if len(messages) > 3:
        logger.debug(f"Message context: {len(messages)} messages, last 2: {[msg.get('role', 'unknown') for msg in messages[-2:]]}")

    try:
        # Determine if tools are needed for this request
        use_tools = needs_tools(user_input)
        
        # Create a simple spinner for text-only mode
        text_spinner = None
        
        if use_tools:
            print(f"🎲 Processing D&D request: \"{user_input}\"")
        else:
            text_spinner = Spinner("💬 Eldran is thinking")
            text_spinner.start()
        
        # Use streaming with smart tool detection
        tool_start_time = time.time()
        
        # Create a simple monitor for non-tool mode to control spinner timing
        simple_monitor = None
        if not use_tools and text_spinner:
            class SimpleMonitor:
                def __init__(self, spinner):
                    self.spinner = spinner
                    self.first_token_received_flag = False
                    self.has_output = False
                
                def start_timing(self):
                    # Simple monitor doesn't need timing, but method is expected
                    pass
                
                def first_token_received(self):
                    if not self.first_token_received_flag:
                        self.spinner.stop(clear_line=True)
                        print("💬 Eldran: ", end="", flush=True)
                        self.first_token_received_flag = True
                        self.has_output = True
                
                def token_received(self, content):
                    if not self.first_token_received_flag:
                        self.first_token_received()
                    print(content, end="", flush=True)
                    self.has_output = True
                
                def finish_timing(self):
                    if self.has_output:
                        print()  # Add newline after response
                    return {}
            
            simple_monitor = SimpleMonitor(text_spinner)
        
        response = client.fast_chat_streaming(
            messages, 
            monitor=performance_monitor if use_tools else simple_monitor, 
            enable_tools=use_tools
        )

        # Stop text spinner if it was running (fallback)
        if text_spinner and text_spinner.running:
            text_spinner.stop(clear_line=True)
            print("💬 Eldran: ", end="", flush=True)
        
        # Handle optimized response
        if hasattr(response, 'get') and response.get('error'):
            safe_print(f"\n❌ Error: {response['error']}")
            continue
        elif isinstance(response, dict) and "error" in response:
            safe_print(f"\n❌ Error: {response['error']}")
            continue
        
        # Ensure we have a valid response with content
        if not hasattr(response, 'message') or not response.message:
            safe_print(f"\n❌ Invalid response format")
            continue
            
        output = response.message.content.strip() if response.message.content else ""
        
        # Handle tool calls with dual-mode system
        if hasattr(response.message, 'tool_calls') and response.message.tool_calls:
            # Add assistant message first
            messages.append({"role": "assistant", "content": output})
            
            if use_tools:
                print(f"\n🎲 Tool Results:")
            
            # Use dual-mode tool manager to process the request
            try:
                tool_responses = asyncio.run(unified_tool_manager.process_request(user_input, response))
                
                # Process each tool response
                for tool_response in tool_responses:
                    if tool_response.success:
                        # Handle successful tool execution
                        if tool_response.tool_type == ToolType.NATIVE:
                            if use_tools:
                                print(f"  ⚡ {tool_response.tool_name} executed ({tool_response.execution_time:.2f}s)")
                            
                            messages.append({
                                "role": "tool",
                                "name": tool_response.tool_name,
                                "content": json.dumps(tool_response.result)
                            })
                            
                            # Don't reset context for native tools like search_web and finance
                            if tool_response.tool_name not in ["search_web", "finance_price_history", "finance_company_financials"]:
                                print("\n🔄 Refreshing context for optimal performance...")
                                original_system = messages[0]
                                messages.clear()
                                messages.append(original_system)
                                logger.debug(f"Context reset after {tool_response.tool_name} tool execution")
                        
                        else:  # CUSTOM D&D tools
                            result = tool_response.result
                            description = result.get('description', str(result)) if isinstance(result, dict) else str(result)
                            
                            if use_tools:
                                print(f"  🎲 {description}")
                            
                            messages.append({
                                "role": "tool", 
                                "name": tool_response.tool_name,
                                "content": json.dumps(result)
                            })
                            
                            # Special handling for 'go' tool
                            if tool_response.tool_name == "go":
                                print(f"\n📖 Eldran tells the story of your journey...")
                                
                                # Create a story-specific monitor to handle proper display
                                class StoryMonitor:
                                    def __init__(self):
                                        self.story_started = False
                                        self.spinner = Spinner("📖 Weaving your tale")
                                        self.spinner.start()
                                    
                                    def start_timing(self):
                                        pass
                                    
                                    def first_token_received(self):
                                        if not self.story_started:
                                            self.spinner.stop(clear_line=True)
                                            time.sleep(0.1)
                                            print("💬 Eldran: ", end="", flush=True)
                                            self.story_started = True
                                    
                                    def token_received(self, content):
                                        if not self.story_started:
                                            self.first_token_received()
                                        print(content, end="", flush=True)
                                    
                                    def finish_timing(self):
                                        if self.story_started:
                                            print("\n")
                                        return {}
                                
                                story_monitor = StoryMonitor()
                                
                                story_response = client.fast_chat_streaming(
                                    messages, 
                                    monitor=story_monitor,
                                    enable_tools=False
                                )
                                
                                if story_monitor.spinner.running:
                                    story_monitor.spinner.stop(clear_line=True)
                                
                                if hasattr(story_response, 'message') and story_response.message.content:
                                    story_content = story_response.message.content.strip()
                                    messages.append({"role": "assistant", "content": story_content})
                                    
                                    # SMART RESET: Clear context after story generation
                                    print("\n🔄 Refreshing context for optimal performance...")
                                    
                                    current_location = result.get("setting", "unknown location") if isinstance(result, dict) else "unknown location"
                                    original_system = messages[0]
                                    messages.clear()
                                    messages.append(original_system)
                                    
                                    location_context = f"You are currently at: {current_location}. Ready for your next adventure!"
                                    messages.append({"role": "assistant", "content": location_context})
                                    
                                    logger.debug(f"Context reset after story generation. Current location: {current_location}")
                                else:
                                    print(f"💬 Eldran: The path ahead is shrouded in mystery...")
                                    messages.append({"role": "assistant", "content": "The path ahead is shrouded in mystery..."})
                            else:
                                # SMART RESET: Reset after other D&D tools
                                print("\n🔄 Refreshing context for optimal performance...")
                                original_system = messages[0]
                                messages.clear()
                                messages.append(original_system)
                                logger.debug(f"Context reset after {tool_response.tool_name} tool execution")
                    
                    else:
                        # Handle tool execution failure
                        error_msg = f"Error executing {tool_response.tool_name}: {tool_response.error_message}"
                        logger.debug(f"Tool execution failed: {error_msg}")
                        
                        # UNIVERSAL FALLBACK: Retry as narrative when tool fails
                        print("\n💬 Eldran: ", end="", flush=True)
                        fallback_response = client.fast_chat_streaming(
                            messages[:-1] + [{"role": "user", "content": user_input}],
                            monitor=None,
                            enable_tools=False
                        )
                        
                        if hasattr(fallback_response, 'message') and fallback_response.message.content:
                            fallback_content = fallback_response.message.content.strip()
                            print()
                            messages.append({"role": "assistant", "content": fallback_content})
                            logger.debug(f"Successful fallback to narrative for {tool_response.tool_name}")
                            
                            print("\n🔄 Refreshing context for optimal performance...")
                            original_system = messages[0]
                            messages.clear()
                            messages.append(original_system)
                        else:
                            fallback_msg = "The situation unfolds in unexpected ways..."
                            print(fallback_msg)
                            messages.append({"role": "assistant", "content": fallback_msg})
                
                # Show tool usage statistics periodically
                if len(tool_responses) > 0 and unified_tool_manager.stats["total_requests"] % 10 == 0:
                    stats = unified_tool_manager.get_statistics()
                    logger.debug(f"Tool stats: Native={stats['native_tools_executed']}, Custom={stats['custom_tools_executed']}, Mixed={stats['mixed_requests']}")
                    
            except Exception as e:
                logger.error(f"Error in dual-mode tool processing: {e}")
                # Fallback to legacy tool handling
                print(f"\n⚠️ Falling back to legacy tool handling...")
                
                # Legacy fallback code here (simplified)
                for tool_call in response.message.tool_calls:
                    tool_name = tool_call.function.name
                    try:
                        if isinstance(tool_call.function.arguments, dict):
                            args = tool_call.function.arguments
                        elif isinstance(tool_call.function.arguments, str):
                            args = json.loads(tool_call.function.arguments)
                        else:
                            args = {}
                        
                        if tool_name in tool_schemas:
                            result = execute_tool(tool_name, args)
                            description = result.get('description', str(result)) if isinstance(result, dict) else str(result)
                            if use_tools:
                                print(f"  🎲 {description}")
                            messages.append({"role": "tool", "name": tool_name, "content": json.dumps(result)})
                        elif tool_name in built_in_tools:
                            if use_tools:
                                print(f"  ⚡ {tool_name} executed")
                            messages.append({"role": "tool", "name": tool_name, "content": f"Tool {tool_name} executed by oss-gpt"})
                    except Exception as inner_e:
                        logger.error(f"Legacy fallback also failed for {tool_name}: {inner_e}")
                        print(f"  ❌ Tool {tool_name} failed: {inner_e}")
        else:
            # No tool calls, just add the response
            if output:  # Only add non-empty responses
                messages.append({"role": "assistant", "content": output})
            else:
                # UNIVERSAL FALLBACK: If empty response, retry as fresh narrative
                logger.debug("Empty response received, attempting narrative fallback")
                print("\n💬 Eldran: ", end="", flush=True)
                
                fallback_response = client.fast_chat_streaming(
                    [messages[0]] + [{"role": "user", "content": user_input}],  # System + fresh user input
                    monitor=None,
                    enable_tools=False  # Pure narrative mode
                )
                
                if hasattr(fallback_response, 'message') and fallback_response.message.content:
                    fallback_content = fallback_response.message.content.strip()
                    print()  # Add newline after response
                    messages.append({"role": "assistant", "content": fallback_content})
                else:
                    # Last resort fallback
                    fallback_msg = "The adventure continues in mysterious ways..."
                    print(fallback_msg)
                    messages.append({"role": "assistant", "content": fallback_msg})
            
        # Clean performance summary for tool requests only
        if use_tools and hasattr(performance_monitor, 'token_count') and performance_monitor.token_count > 0:
            print()  # Add newline for separation
        
        # Periodic memory cleanup for performance
        if len(messages) % 10 == 0:
            cleanup_memory()

    except KeyboardInterrupt:
        # Stop any running spinners
        if 'text_spinner' in locals() and text_spinner:
            text_spinner.stop(clear_line=True)
        performance_monitor.spinner.stop(clear_line=True)
        print("\n👋 Goodbye!")
        break
    except Exception as e:
        # Stop any running spinners on error
        if 'text_spinner' in locals() and text_spinner:
            text_spinner.stop(clear_line=True)
        performance_monitor.spinner.stop(clear_line=True)
        print(f"An error occurred: {e}")
        continue
