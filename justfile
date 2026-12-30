# Show the recipes for this repository
default:
    @just --list

# Put find-recipes, find-recipes-web, import-recipes, export-recipes and shopping-list on the PATH, running from this checkout
install:
    uv tool install --force --editable .

# Run the tests
test:
    uv run pytest -q

# Search from the terminal
find *ARGS:
    uv run find-recipes {{ARGS}}

# Serve the phone page on localhost:9926
web:
    uv run find-recipes-web

# How many of the top five are right, for the model in use or another one
compare *MODEL:
    uv run python experiments/2026-12-23-model-comparison/compare.py {{MODEL}}

# Try the page without Mealie: twelve sample recipes on localhost:9926
demo:
    uv run python demo/demo.py

# Let Claude Code use the search in every session on this machine
install-skill:
    mkdir -p ~/.claude/skills
    ln -sfn {{justfile_directory()}}/skills/recipes ~/.claude/skills/recipes
