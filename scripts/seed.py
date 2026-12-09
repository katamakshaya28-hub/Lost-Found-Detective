"""Print tiny demo records suitable for Firestore seeding."""
import json

SEED = [
    {"kind":"lost","description":"Blue canvas backpack with a stitched mountain patch","location_name":"Riverside Park","latitude":37.77,"longitude":-122.42,"category":"bag"},
    {"kind":"found","description":"Navy backpack with a small mountain patch on the front","location_name":"Riverside Park","latitude":37.771,"longitude":-122.421,"category":"bag","hidden_detail":"A green notebook inside"},
    {"kind":"lost","description":"Silver water bottle with a dent near the cap","location_name":"Central Library","latitude":37.78,"longitude":-122.41,"category":"bottle"},
]

if __name__ == "__main__":
    print(json.dumps(SEED, indent=2))
