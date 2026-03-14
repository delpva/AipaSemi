"""
recipe_manager.py
Manages the loading, saving, muting, and execution of Recipes.
Recipes are Python scripts stored in a recipes/user/ folder.
Metadata (name, description, activation phrase, muted state) is stored in recipes.json.
"""

import json
import os
import subprocess
import sys
import threading

RECIPES_DIR = os.path.join(os.path.dirname(__file__), "user")
RECIPES_META_FILE = os.path.join(os.path.dirname(__file__), "recipes.json")


def _ensure_dirs():
    os.makedirs(RECIPES_DIR, exist_ok=True)


def load_recipes() -> list:
    """Load all recipe metadata from recipes.json."""
    _ensure_dirs()
    if not os.path.exists(RECIPES_META_FILE):
        return []
    try:
        with open(RECIPES_META_FILE, "r") as f:
            return json.load(f)
    except Exception:
        return []


def save_recipes(recipes: list):
    """Save recipe metadata list to recipes.json."""
    _ensure_dirs()
    with open(RECIPES_META_FILE, "w") as f:
        json.dump(recipes, f, indent=2)


def get_recipe(recipe_id: str) -> dict | None:
    """Get a single recipe by its ID."""
    recipes = load_recipes()
    for r in recipes:
        if r.get("id") == recipe_id:
            return r
    return None


def add_recipe(name: str, code: str, description: str, activation: str) -> str:
    """
    Add a new recipe. Creates the Python file and adds metadata.
    Returns the new recipe ID.
    """
    _ensure_dirs()
    recipes = load_recipes()

    # Generate a unique ID
    import uuid
    recipe_id = str(uuid.uuid4())[:8]
    filename = f"{recipe_id}.py"
    filepath = os.path.join(RECIPES_DIR, filename)

    # Write the Python file
    with open(filepath, "w") as f:
        f.write(code)

    recipe = {
        "id": recipe_id,
        "name": name,
        "filename": filename,
        "description": description,
        "activation": activation,
        "muted": False,
        "developer_locked": False,
    }
    recipes.append(recipe)
    save_recipes(recipes)
    return recipe_id


def update_recipe(recipe_id: str, name: str = None, code: str = None,
                  description: str = None, activation: str = None):
    """Update recipe metadata and/or code."""
    recipes = load_recipes()
    for r in recipes:
        if r.get("id") == recipe_id:
            if name is not None:
                r["name"] = name
            if description is not None:
                r["description"] = description
            if activation is not None:
                r["activation"] = activation
            if code is not None and not r.get("developer_locked"):
                filepath = os.path.join(RECIPES_DIR, r["filename"])
                with open(filepath, "w") as f:
                    f.write(code)
            break
    save_recipes(recipes)


def delete_recipe(recipe_id: str):
    """Delete a recipe's file and metadata."""
    recipes = load_recipes()
    updated = []
    for r in recipes:
        if r.get("id") == recipe_id:
            filepath = os.path.join(RECIPES_DIR, r.get("filename", ""))
            if os.path.exists(filepath):
                os.unlink(filepath)
        else:
            updated.append(r)
    save_recipes(updated)


def set_muted(recipe_id: str, muted: bool):
    """Mute or unmute a recipe."""
    recipes = load_recipes()
    for r in recipes:
        if r.get("id") == recipe_id:
            r["muted"] = muted
            break
    save_recipes(recipes)


def get_recipe_code(recipe_id: str) -> str:
    """Read and return the Python code for a recipe."""
    recipe = get_recipe(recipe_id)
    if not recipe:
        return ""
    filepath = os.path.join(RECIPES_DIR, recipe.get("filename", ""))
    if not os.path.exists(filepath):
        return ""
    with open(filepath, "r") as f:
        return f.read()


def find_matching_recipe(user_text: str) -> dict | None:
    """
    Check if the user's message matches any active recipe's activation phrase.
    Returns the recipe dict if found, else None.
    """
    recipes = load_recipes()
    user_lower = user_text.lower()
    for r in recipes:
        if r.get("muted"):
            continue
        activation = r.get("activation", "").lower()
        if activation and activation in user_lower:
            return r
    return None


def execute_recipe(recipe_id: str, on_output=None, on_done=None):
    """
    Execute a recipe's Python script in a subprocess.
    on_output(line: str): called for each line of stdout/stderr
    on_done(returncode: int): called when execution completes
    """
    recipe = get_recipe(recipe_id)
    if not recipe:
        if on_done:
            on_done(1)
        return

    filepath = os.path.join(RECIPES_DIR, recipe.get("filename", ""))
    if not os.path.exists(filepath):
        if on_output:
            on_output(f"[Error] Recipe file not found: {filepath}")
        if on_done:
            on_done(1)
        return

    def _run():
        try:
            proc = subprocess.Popen(
                [sys.executable, filepath],
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True
            )
            for line in proc.stdout:
                if on_output:
                    on_output(line.rstrip())
            proc.wait()
            if on_done:
                on_done(proc.returncode)
        except Exception as e:
            if on_output:
                on_output(f"[Error] {e}")
            if on_done:
                on_done(1)

    t = threading.Thread(target=_run, daemon=True)
    t.start()
