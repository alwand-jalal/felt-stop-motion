"""The film that is being made right now. make.py and every checking tool ask here for its scenes.

Q must define:  SCENE  letter -> function that builds the set and returns (pose(t), windows)
                CAMS   letter -> arguments for film.camera
                SPAN   letter -> (first frame, frame after the last one), 24 frames a second, even numbers
SHOTS=shots2 blender ...   shows the finished squirrel film instead (a worked example of 14 scenes).
"""
import importlib, os
Q = importlib.import_module(os.environ.get('SHOTS', 'myshots'))
