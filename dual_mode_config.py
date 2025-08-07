#!/usr/bin/env python3
"""
Configuration file for the dual-mode tool detection system.

This file contains all configuration options for customizing the behavior
of the dual-mode tool system.
"""

# Tool configuration
NATIVE_TOOLS = [
    "search_web",
    "get_url_content", 
    "finance_price_history",
    "finance_company_financials"
]

# Custom D&D tool schemas (you can modify these)
CUSTOM_TOOL_SCHEMAS = {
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

# Classification patterns for tool detection
CLASSIFICATION_PATTERNS = {
    # Native tool patterns
    'native': {
        'search_web': [
            r'\b(search|find|look up|google|web)\b.*\b(weather|news|current|today|recent)\b',
            r'\b(what.*happening|current events|latest news)\b',
            r'\b(search.*web|web search|internet search)\b',
            r'\b(city|weather|temperature|forecast)\b.*\b(in|at|for)\b',
            r'\b(smederevo|weather|current)\b',  # Specific patterns
            r'\b(search)\b.*\b(web|internet|online)\b',  # General search web patterns
            r'\b(search)\b.*\b(for|about)\b',  # Search for/about anything
            r'\b(web search|google search|internet search)\b',  # Direct search commands
            r'\b(search the web|search online)\b'  # Explicit web search
        ],
        'finance': [
            r'\b(stock|price|market|trading|financial|economy|nasdaq|dow)\b',
            r'\b(finance|investment|portfolio|shares|dividend)\b',
            r'\b(company.*financials|quarterly report|earnings)\b'
        ]
    },
    
    # Custom D&D tool patterns
    'custom': {
        'roll_dice': [
            r'\b(roll|dice|d\d+|die)\b',
            r'\b(\d+d\d+|\dd\d+|roll.*\d+)\b',
            r'\b(random|chance|luck)\b'
        ],
        'roll_attack': [
            r'\b(attack|hit|strike|weapon|sword|bow|damage)\b',
            r'\b(combat|fight|battle)\b'
        ],
        'roll_saving_throw': [
            r'\b(save|saving throw|resist|constitution|dexterity|wisdom)\b',
            r'\b(dc\s*\d+|difficulty class)\b'
        ],
        'roll_ability_check': [
            r'\b(check|skill|ability|perception|investigation|stealth)\b',
            r'\b(athletics|acrobatics|insight|persuasion)\b'
        ],
        'get_spell_info': [
            r'\b(spell|magic|cast|fireball|cure|shield)\b',
            r'\b(spell.*level|magic.*missile)\b'
        ],
        'get_monster_stats': [
            r'\b(monster|creature|beast|dragon|goblin|orc)\b',
            r'\b(stats|hp|armor class|challenge rating)\b'
        ],
        'go': [
            r'\b(go|move|travel|walk|run)\b.*\b(north|south|east|west|left|right|up|down)\b',
            r'\b(direction|navigate|explore)\b'
        ]
    },
    
    # General D&D context patterns
    'dnd_context': [
        r'\b(d&d|dnd|dungeons.*dragons|rpg|character|adventure)\b',
        r'\b(dm|dungeon master|campaign|session)\b',
        r'\b(level|class|race|stats|abilities)\b'
    ]
}

# System messages and prompts
SYSTEM_MESSAGES = {
    'dual_mode': (
        "You are Eldran the Loremaster, a D&D assistant with access to both D&D mechanics tools "
        "and real-world information tools. Use D&D tools (roll_dice, attack, etc.) for game mechanics "
        "and dice rolls. Use search_web for current information like weather, news, or real-world facts. "
        "Use finance tools for market/economic data. Be concise, engaging, and choose the right tool "
        "for each task. When you see a 'go' tool result, tell an immersive short adventure story "
        "based on the direction, setting, mood, and theme provided. Make the story vivid, engaging, "
        "and about 2-3 sentences long."
    ),
    
    'legacy': (
        "You are Eldran the Loremaster, a D&D assistant. Be concise, engaging, and use function calls "
        "for dice rolls and game mechanics. When you see a 'go' tool result, tell an immersive short "
        "adventure story based on the direction, setting, mood, and theme provided. Make the story "
        "vivid, engaging, and about 2-3 sentences long."
    )
}

# Performance and behavior settings
PERFORMANCE_SETTINGS = {
    # Tool execution settings
    'max_concurrent_tools': 3,
    'tool_timeout_seconds': 30,
    'enable_tool_caching': True,
    
    # Classification settings
    'classification_confidence_threshold': 0.6,
    'enable_mixed_tool_detection': True,
    'prioritize_native_tools': True,  # In mixed scenarios
    
    # Context management
    'reset_context_after_dnd_tools': True,
    'preserve_context_for_native_tools': True,
    'max_context_length': 8192,
    
    # Statistics and monitoring
    'enable_statistics_tracking': True,
    'log_tool_performance': True,
    'statistics_report_interval': 10,  # Every N requests
    
    # Fallback behavior
    'enable_legacy_fallback': True,
    'enable_narrative_fallback': True,
    'fallback_on_tool_failure': True
}

# Logging and debugging settings
LOGGING_SETTINGS = {
    'log_level': 'WARNING',  # DEBUG, INFO, WARNING, ERROR
    'log_tool_calls': False,
    'log_classification_results': False,
    'log_performance_metrics': False,
    'enable_debug_mode': False
}

# Native tool descriptions for unified tool list
NATIVE_TOOL_DESCRIPTIONS = {
    "search_web": "Search the web for current information, news, weather, or any real-time data",
    "get_url_content": "Get content from a specific URL",
    "finance_price_history": "Get price history for financial instruments",
    "finance_company_financials": "Get company financial information and metrics"
}

# Custom tool parameter definitions (for OpenAI function format)
CUSTOM_TOOL_PARAMETERS = {
    "roll_dice": {
        "sides": {"type": "integer", "description": "Number of sides on the dice"},
        "count": {"type": "integer", "description": "Number of dice to roll", "default": 1}
    },
    "roll_attack": {
        "weapon": {"type": "string", "description": "Weapon type"},
        "modifier": {"type": "integer", "description": "Attack modifier"},
        "damage_die": {"type": "string", "description": "Damage dice (e.g., 1d8+3)", "default": "1d6"},
        "advantage": {"type": "boolean", "description": "Roll with advantage", "default": False}
    },
    "roll_saving_throw": {
        "ability": {"type": "string", "description": "Ability being tested (e.g., dexterity, constitution)"},
        "modifier": {"type": "integer", "description": "Ability modifier"},
        "dc": {"type": "integer", "description": "Difficulty Class"},
        "advantage": {"type": "boolean", "description": "Roll with advantage", "default": False}
    },
    "roll_ability_check": {
        "ability": {"type": "string", "description": "Ability or skill being tested"},
        "modifier": {"type": "integer", "description": "Ability/skill modifier"},
        "dc": {"type": "integer", "description": "Difficulty Class (optional)"},
        "advantage": {"type": "boolean", "description": "Roll with advantage", "default": False}
    },
    "roll_initiative": {
        "modifier": {"type": "integer", "description": "Initiative modifier"},
        "character_name": {"type": "string", "description": "Character name", "default": "Character"}
    },
    "get_spell_info": {
        "spell_name": {"type": "string", "description": "Name of the spell"},
        "level": {"type": "integer", "description": "Spell level (optional)"}
    },
    "get_monster_stats": {
        "monster": {"type": "string", "description": "Monster name"},
        "challenge_rating": {"type": "number", "description": "Challenge rating (optional)"}
    },
    "go": {
        "direction": {
            "type": "string", 
            "description": "Direction to move", 
            "enum": ["left", "right", "up", "down", "north", "south", "east", "west"]
        }
    }
}

# Feature flags for easy enabling/disabling of functionality
FEATURE_FLAGS = {
    'enable_dual_mode': True,
    'enable_tool_classification': True,
    'enable_native_tools': True,
    'enable_custom_tools': True,
    'enable_mixed_tool_calls': True,
    'enable_performance_monitoring': True,
    'enable_statistics': True,
    'enable_fallback_handling': True,
    'enable_context_management': True
}

# Validation rules
VALIDATION_RULES = {
    'max_tool_calls_per_request': 5,
    'max_parameter_length': 1000,
    'allowed_parameter_types': ['string', 'integer', 'number', 'boolean', 'array', 'object'],
    'max_tool_execution_time': 30.0,  # seconds
    'max_tool_response_size': 10000,  # characters
}

def get_config(section=None):
    """Get configuration section or all configuration"""
    config = {
        'native_tools': NATIVE_TOOLS,
        'custom_tool_schemas': CUSTOM_TOOL_SCHEMAS,
        'classification_patterns': CLASSIFICATION_PATTERNS,
        'system_messages': SYSTEM_MESSAGES,
        'performance_settings': PERFORMANCE_SETTINGS,
        'logging_settings': LOGGING_SETTINGS,
        'native_tool_descriptions': NATIVE_TOOL_DESCRIPTIONS,
        'custom_tool_parameters': CUSTOM_TOOL_PARAMETERS,
        'feature_flags': FEATURE_FLAGS,
        'validation_rules': VALIDATION_RULES
    }
    
    if section:
        return config.get(section, {})
    return config

def update_config(section, updates):
    """Update configuration section"""
    globals()[section.upper()] = {**globals()[section.upper()], **updates}

def is_feature_enabled(feature_name):
    """Check if a feature is enabled"""
    return FEATURE_FLAGS.get(feature_name, False)

def get_system_message(mode='dual_mode'):
    """Get system message for specified mode"""
    return SYSTEM_MESSAGES.get(mode, SYSTEM_MESSAGES['dual_mode'])

if __name__ == "__main__":
    # Configuration test
    print("🔧 DUAL-MODE TOOL CONFIGURATION")
    print("="*40)
    
    config = get_config()
    print(f"Native tools: {len(config['native_tools'])}")
    print(f"Custom tools: {len(config['custom_tool_schemas'])}")
    print(f"Feature flags: {sum(config['feature_flags'].values())}/{len(config['feature_flags'])} enabled")
    
    print("\nEnabled features:")
    for feature, enabled in config['feature_flags'].items():
        status = "✓" if enabled else "✗"
        print(f"  {status} {feature}")
    
    print(f"\nSystem message length: {len(get_system_message())} characters")
    print("Configuration loaded successfully!")