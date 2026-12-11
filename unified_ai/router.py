from .accounts import PROVIDERS

# Model ids are CONFIGURABLE DEFAULTS: verify them against each provider's current docs.
TIERS = {"anthropic": {"cheap": "claude-haiku-5-5", "strong": "claude-sonnet-5-5"},
         "openai": {"cheap": "gpt-5-mini", "strong": "gpt-5"},
         "gemini": {"cheap": "gemini-2.5-flash", "strong": "gemini-2.5-pro"},
         "nvidia": {"cheap": "nvidia/nemotron-3.5-lightning-30b-a3b", "strong": "nvidia/nemotron-3-ultra-550b-a55b"}}
AGENT_PREFS = {"coding": ("anthropic", "openai", "gemini"), "debug": ("anthropic", "openai", "gemini"),
               "research": ("gemini", "openai", "anthropic"), "analysis": ("gemini", "anthropic", "openai"),
               "writing": ("anthropic", "openai", "gemini"), "reasoning": ("openai", "anthropic", "gemini")}

AGENT_PREFS = {k: v + ("nvidia",) for k, v in AGENT_PREFS.items()}

class NoAccountAvailable(Exception):
    pass

class Router:
    def __init__(self, accounts, tiers=None):
        self.accounts, self.tiers = accounts, tiers or TIERS
    def pick(self, agent, tier, exclude_accounts=(), exclude_providers=()):
        prefs = AGENT_PREFS.get(agent, PROVIDERS)
        for avoid in (tuple(exclude_providers), ()):  # 2nd pass: relax provider exclusion
            order = sorted((p for p in prefs if p not in avoid), key=lambda p: prefs.index(p) + self.accounts.penalty(p))
            for prov in order:  # preference rank + measured error/latency penalty
                cands = self.accounts.available(prov, exclude_accounts)
                if cands:
                    return cands[0], self.tiers[prov][tier]
        raise NoAccountAvailable("no usable account (disabled, rate-limited, over budget or none configured)")
