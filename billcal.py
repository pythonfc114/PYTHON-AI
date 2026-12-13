product_name = input("Enter the product name: ")
product_price = float(input("Enter the price: "))
product_quantity = int(input("How many? : "))

total = product_price * product_quantity

print("========== RECEIPT =========")
print(f"Product Name : {product_name}")
print(f"Total : {total:.2f} THB.")