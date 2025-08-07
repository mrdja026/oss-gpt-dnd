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
    
    def fast_chat(self, messages, stream=False):
        """Optimized chat with minimal overhead and smart context management"""
        try:
            # Use only recent context to reduce processing time
            recent_messages = messages[-5:] if len(messages) > 5 else messages
            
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

# 3. Convert custom tools to Ollama native format
def create_ollama_tools():
    """Convert our D&D tool schemas to Ollama native format"""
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
        # Add other tools similarly...
        
        ollama_tools.append(tool_def)
    return ollama_tools

# Simplified, performance-focused system messages
messages = [
    {
        "role": "system",
        "content": "You are Eldran the Loremaster, a D&D assistant. Be concise, engaging, and use function calls for dice rolls and game mechanics."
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
    
    return {"error": f"Tool {tool_name} not implemented yet"}

# Memory management functions
def cleanup_memory():
    """Periodic memory cleanup for optimal performance"""
    gc.collect()

def manage_conversation_memory(messages, max_history=6):
    """Keep only recent conversation to reduce context processing"""
    if len(messages) > max_history:
        # Keep system message + recent exchanges  
        system_msgs = [msg for msg in messages if msg.get('role') == 'system']
        recent_msgs = messages[-(max_history-len(system_msgs)):]
        return system_msgs + recent_msgs
    return messages

print("🎲 Optimized D&D Assistant Ready! Type 'exit' to quit.\n")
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
            print(f"   Example: {json.dumps(schema['example'])}")
        continue

    messages.append({"role": "user", "content": user_input})
    
    # Apply memory management
    messages = manage_conversation_memory(messages)

    try:
        # Use optimized client for faster responses
        start_time = time.time()
        response = client.fast_chat(messages, stream=False)

        # Handle optimized response
        if "error" in response:
            safe_print(f"Error: {response['error']}")
            continue
            
        output = response.message.content.strip()
        safe_print(output, "Eldran: ")
        
        # Performance monitoring (only log slow responses)
        response_time = time.time() - start_time
        if response_time > 2.0:
            print(f" [Response time: {response_time:.1f}s]")
        
        # Check for tool calls
        if hasattr(response.message, 'tool_calls') and response.message.tool_calls:
            # Add assistant message first
            messages.append({"role": "assistant", "content": output})
            
            # Process tool calls
            for tool_call in response.message.tool_calls:
                tool_name = tool_call.function.name
                
                try:
                    # Handle arguments
                    if isinstance(tool_call.function.arguments, dict):
                        args = tool_call.function.arguments
                    elif isinstance(tool_call.function.arguments, str):
                        args = json.loads(tool_call.function.arguments)
                    else:
                        args = {}
                    
                    # Execute D&D tools
                    if tool_name in tool_schemas:
                        result = execute_tool(tool_name, args)
                        description = result.get('description', str(result)) if isinstance(result, dict) else str(result)
                        safe_print(f"[{tool_name.replace('_', ' ').title()}: {description}]")
                        
                        messages.append({
                            "role": "tool", 
                            "name": tool_name,
                            "content": json.dumps(result)
                        })
                    
                    # Acknowledge native tools
                    elif tool_name in built_in_tools:
                        safe_print(f"[Native Tool: {tool_name} executed]")
                        messages.append({
                            "role": "tool",
                            "name": tool_name, 
                            "content": f"Tool {tool_name} executed by oss-gpt"
                        })
                        
                except Exception as e:
                    error_msg = f"Error executing {tool_name}: {str(e)}"
                    safe_print(f"[Tool Error: {error_msg}]")
        else:
            # No tool calls, just add the response
            messages.append({"role": "assistant", "content": output})
        
        # Periodic memory cleanup for performance
        if len(messages) % 10 == 0:
            cleanup_memory()

    except KeyboardInterrupt:
        print("\n👋 Goodbye!")
        break
    except Exception as e:
        print(f"An error occurred: {e}")
        continue
