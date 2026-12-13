for i in range(3):
    password = input("Enter password: ")
    if password == "hello123":
        print("Access Granted")
        break
    elif i == 2:
        print("Account Locked")
        break
    else:
        print("Access Denied")
