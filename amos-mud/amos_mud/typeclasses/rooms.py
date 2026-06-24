"""
Room

Rooms are simple containers that has no location of their own.

"""

from evennia.objects.objects import DefaultRoom

from .objects import ObjectParent


class Room(ObjectParent, DefaultRoom):
    """
    Rooms are like any Object, except their location is None
    (which is default). They also use basetype_setup() to
    add locks so they cannot be puppeted or picked up.
    (to change that, use at_object_creation instead)

    See mygame/typeclasses/objects.py for a list of
    properties and methods available on all Objects.
    """

    pass


import requests
import urllib.parse

class MemexDirectoryRoom(Room):
    """
    A room representing a directory indexed in Memex.
    The room's db.path holds the absolute path.
    """
    def return_appearance(self, looker, **kwargs):
        path = self.db.path or "/"
        
        text = f"|c{path}|n\n"
        text += "You are standing in a Memex-indexed directory structure.\n\n"
        
        try:
            # Query Memex for all files containing this path string
            q = urllib.parse.quote(path)
            res = requests.get(f"http://host.docker.internal:8001/api/search?q={q}&limit=1000", timeout=10)
            if res.status_code == 200:
                results = res.json()
                
                children_dirs = set()
                children_files = []
                
                for item in results:
                    meta = item.get("metadata", {})
                    # Fallback to checking the raw_input if absolute_path is missing
                    item_path = meta.get("absolute_path") or item.get("raw_input", "")
                    
                    if item_path.startswith(path):
                        # Extract the remainder of the path after the current directory
                        remainder = item_path[len(path):].lstrip("/")
                        if not remainder:
                            continue
                            
                        if "/" in remainder:
                            top_dir = remainder.split("/")[0]
                            children_dirs.add(top_dir)
                        else:
                            children_files.append(remainder)
                
                if children_dirs:
                    text += "|wDirectories (Exits):|n\n"
                    for d in sorted(list(children_dirs)):
                        text += f"  |y{d}/|n\n"
                        
                if children_files:
                    text += "\n|wFiles (Objects):|n\n"
                    for f in sorted(children_files):
                        text += f"  |g{f}|n\n"
                        
                if not children_dirs and not children_files:
                    text += "|x(Memex returned no children for this exact path.)|n\n"
            else:
                text += "|rMemex API returned an error.|n"
        except Exception as e:
            text += f"|rFailed to contact Memex: {e}|n"
            
        return text
