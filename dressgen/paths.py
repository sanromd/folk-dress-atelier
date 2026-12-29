"""Where the engine lives and where design outputs go.

ENGINE_ROOT is this repository (folk-dress-atelier). PROJECT_ROOT is the folder that holds
designs/<slug>/ outputs: the engine repository by default, or the folder named by the
environment variable DRESSGEN_PROJECT. A design repository that has the atelier as a git
submodule sets DRESSGEN_PROJECT to its own root, so outputs land in its designs/ folder.
"""
import os

ENGINE_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECT_ROOT = os.path.abspath(os.environ.get("DRESSGEN_PROJECT") or ENGINE_ROOT)
