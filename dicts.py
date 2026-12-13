student = {
    "Name" : "Brian",
    "Age" : "21",
    "City" : "Sydney",
    "Pet" : ["Dog", "Cat"]
}

print(student)
print(student["Pet"][1])

student.update({"Country" : "Australia"})
print(student)
print(student.keys())
print(student.values())
print(student.get("Email", "Not Found"))

for k, v in student.items():
    print(k, v)

for k in student.keys():
    print(k)