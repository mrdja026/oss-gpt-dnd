import json
import random
import logging
from ollama import Client

# Set up logging
logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[logging.FileHandler("dnd_debug.log"), logging.StreamHandler()]
)
logger = logging.getLogger(__name__)

# 1. Initialize Ollama client
client = Client()
model_name = "gpt-oss:20b"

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

# 3. Harmony-style startup messages
messages = [
    {
        "role": "system",
        "content": (
            "Reasoning: high\n"
            "Enable channels: analysis, commentary, final\n"
            "Built-in tools: " + ", ".join(built_in_tools)
        )
    },
    {
        "role": "developer",
        "content": (
            "You are Eldran the Loremaster, a creative Dungeons & Dragons campaign writer.  \n"
            "• Paint vivid scenes, craft NPCs with personality, and weave plot twists.  \n"
            "• When you need to roll dice, emit exactly JSON on one line, e.g.:  \n"
            "  {\"tool\":\"roll_dice\",\"args\":{\"sides\":20}}  \n"
            "• After the JSON tool call, wait for its result before continuing narration."
        )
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

print("Type 'help' to list tools, 'exit' to quit.\n")
logger.info("Session started.")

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
    logger.debug(f"User message appended: {user_input}")

    # Build prompt text
    prompt_text = "\n".join(f"{m['role'].upper()}: {m['content']}" for m in messages)
    logger.debug(f"Constructed prompt: {prompt_text}")

    try:
        # 4. Invoke Ollama generate endpoint
        response = client.generate(model=model_name, prompt=prompt_text)
        logger.debug(f"Ollama response object: {response}")

        # Extract response text from 'response' field
        if hasattr(response, "response"):
            output = response.response
        elif isinstance(response, dict) and "response" in response:
            output = response["response"]
        else:
            logger.error(f"'response' field missing in Ollama response: {response}")
            raise KeyError("'response' not in Ollama response")

        output = output.strip()
        print("Eldran:", output)
        logger.info(f"Eldran response: {output}")
        messages.append({"role": "assistant", "content": output})

        # Detect and execute JSON tool calls
        try:
            payload = json.loads(output)
            tool_name = payload.get("tool")
            args = payload.get("args", {})
            
            if tool_name in tool_schemas:
                # Validate parameters
                is_valid, validation_result = validate_tool_parameters(tool_name, args)
                
                if is_valid:
                    # Execute tool
                    result = execute_tool(tool_name, args)
                    log_message = f"[{tool_name.replace('_', ' ').title()}: {result.get('description', str(result))}]"
                    print(log_message)
                    logger.info(log_message)
                    
                    messages.append({
                        "role": "tool",
                        "name": tool_name,
                        "content": json.dumps(result)
                    })
                else:
                    # Parameter validation failed - provide example
                    error_message = f"[Tool Error: {validation_result['error']}]"
                    print(error_message)
                    logger.warning(f"Tool validation failed for {tool_name}: {validation_result}")
                    
                    # Add error response to conversation so LLM learns
                    messages.append({
                        "role": "tool",
                        "name": tool_name,
                        "content": json.dumps(validation_result)
                    })
            else:
                logger.warning(f"Unknown tool requested: {tool_name}")
                
        except json.JSONDecodeError:
            logger.debug("No JSON payload detected in response.")

    except Exception as e:
        logger.exception("Error during Ollama generate call")
        print(f"An error occurred: {e}")
        break
