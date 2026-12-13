'''i = 1

while i <= 5:
    print(f"Hello python {i}")
    i += 1
'''

while True:
    password = input("Enter Password: ")

    if password == "1234":
        print("Login Successful")
        break
    print("Wrong Password, Try again!")