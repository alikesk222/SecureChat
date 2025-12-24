import sqlite3

conn = sqlite3.connect('chat.db')
cursor = conn.cursor()

print("=" * 50)
print("VERITABANI DURUMU")
print("=" * 50)

# Users
cursor.execute('SELECT id, username, created_at FROM users')
users = cursor.fetchall()
print(f"\nKULLANICILAR ({len(users)} adet):")
print("-" * 40)
for u in users:
    print(f"  #{u[0]} | {u[1]} | {u[2]}")

# Rooms
cursor.execute('SELECT room_id, name, port, owner_id FROM rooms WHERE is_deleted = 0')
rooms = cursor.fetchall()
print(f"\nODALAR ({len(rooms)} adet):")
print("-" * 40)
for r in rooms:
    print(f"  {r[0]} | {r[1]} | Port: {r[2]} | Owner: {r[3]}")

# Room members
cursor.execute('SELECT room_id, user_id, role FROM room_members')
members = cursor.fetchall()
print(f"\nODA UYELERI ({len(members)} adet):")
print("-" * 40)
for m in members:
    print(f"  Room: {m[0]} | User: {m[1]} | Role: {m[2]}")

conn.close()
