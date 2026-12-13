for i in range(5):
    print("Hello Python")
for i in range(1, 11):
    print("HELLO PYTHON", i)

#range(Start, stop, step)

print("===== Break =====")
for i in range(1, 11):
    if i == 5:
        break
    print("Hello Python", i)

print("===== Continue =====")

for i in range(1, 11):
    if i == 5:
        continue
    print("Hello Python", i)