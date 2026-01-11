<<<<<<< HEAD
HEADER = 64
PORT = 5050
FORMAT = "utf-8"
DISCONNECT_MESSAGE = "DISCONNECT!"

SECRET_KEY = "super_secret_key"   # move to env later
=======
HEADER = 64
PORT = 5050
FORMAT = "utf-8"
DISCONNECT_MESSAGE = "DISCONNECT!"

SECRET_KEY = "super_secret_key"   # move to env later
>>>>>>> e34f88d (Correction of protocol: socketwrapper expects 64-bytes header but server sends newline-delimited JSON, also added jwt authentication login)
DB_NAME = "users.db"