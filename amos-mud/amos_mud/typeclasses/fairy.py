import json
import requests
from twisted.internet import threads
from evennia import DefaultObject, CmdSet
from commands.command import Command

def _fetch_from_memex(query):
    try:
        # We use host.docker.internal to reach the Memex API on the host
        res = requests.post("http://host.docker.internal:8001/api/semantic_search", json={"query": query, "top_k": 1}, timeout=5)
        if res.status_code == 200:
            data = res.json()
            if data and "results" in data and len(data["results"]) > 0:
                best_match = data["results"][0]
                text = best_match.get("content", "").strip()
                # truncate for MUD
                if len(text) > 300:
                    text = text[:300] + "..."
                return text
        return "I'm sorry, I couldn't find anything about that in the Memex archives."
    except Exception as e:
        return f"Bzzt... my connection to the Memex is fuzzy right now. ({e})"

def _handle_memex_result(result, caller, fairy):
    # Emit to the room so everyone sees it
    message = f"|c{fairy.key}|n bobs and says, \"|w{result}|n\""
    caller.location.msg_contents(message)
    # Also send an OOB message to the caller for custom UI rendering if we want!
    caller.msg(text=message, fairy_speak={"name": fairy.key, "text": result})

class CmdAskFairy(Command):
    """
    Ask your fairy companion a question.
    
    Usage:
      ask <fairy> about <topic>
      ask fairy <topic>
      
    The fairy will consult the Memex database and relay the answer.
    """
    key = "ask"
    help_category = "Companions"

    def func(self):
        caller = self.caller
        args = self.args.strip()
        
        if not args:
            caller.msg("Ask about what?")
            return
            
        # Parse out the fairy name if they did 'ask fairy about X'
        if args.startswith("about "):
            args = args[6:]
            
        fairy = self.obj
        caller.msg(f"You ask |c{fairy.key}|n about '{args}'...")
        fairy.location.msg_contents(f"|c{fairy.key}|n glows brightly as it consults the Memex...", exclude=caller)
        
        # Dispatch to twisted thread so we don't block the MUD
        threads.deferToThread(_fetch_from_memex, args).addCallback(_handle_memex_result, caller, fairy)

class FairyCmdSet(CmdSet):
    key = "FairyCmdSet"
    def at_cmdset_creation(self):
        self.add(CmdAskFairy())

class MemexFairy(DefaultObject):
    """
    A personal Memex companion that follows the player.
    """
    def at_object_creation(self):
        self.cmdset.add(FairyCmdSet, persistent=True)
        self.db.desc = "A glowing orb of light. It seems to have a direct link to the Memex."
