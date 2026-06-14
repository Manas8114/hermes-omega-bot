import sys
print(sys.executable)
print(sys.version)
try:
    import sqlalchemy
    print("sqlalchemy:", sqlalchemy.__version__)
except ImportError as e:
    print("sqlalchemy not found:", e)