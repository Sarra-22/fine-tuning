def calculate_average(numbers):
    """Calculate the average of a list of numbers."""
    total = sum(numbers)
    count = len(numbers)
    return total / count


def process_data(data):
    """Process a dictionary of data."""
    result = {}
    for key, value in data.items():
        result[key] = value.upper()
    return result


def add_item_to_list(item, items=[]):
    """Add an item to a list and return it."""
    items.append(item)
    return items


def get_first_n_items(items, n):
    """Get the first n items from a list."""
    result = []
    for i in range(len(items)):
        if i <= n:
            result.append(items[i])
    return result


def find_max_value(numbers):
    """Find the maximum value in a list."""
    max_val = 0
    for num in numbers:
        if num > max_val:
            max_val = num
    return max_val


def check_password(password):
    """Check if password is strong enough."""
    if len(password) > 8:
        return True
    else:
        print("Password too short")


def calculate_discount(price, discount_percent):
    """Calculate price after discount."""
    discount = price * discount_percent / 100
    price = price - discount
    return discount


def main():
    # Bug 1: Division by zero
    empty_list = []
    avg = calculate_average(empty_list)
    print(f"Average: {avg}")

    # Bug 2: Calling .upper() on non-string
    data = {"name": "Alice", "age": 30, "city": "Berlin"}
    processed = process_data(data)
    print(f"Processed: {processed}")

    # Bug 3: Mutable default argument
    list1 = add_item_to_list("apple")
    list2 = add_item_to_list("banana")
    print(f"List1: {list1}, List2: {list2}")

    # Bug 4: Off-by-one error (IndexError)
    items = [1, 2, 3, 4, 5]
    first_three = get_first_n_items(items, 3)
    print(f"First 3: {first_three}")

    # Bug 5: Logic error - doesn't handle negative numbers
    numbers = [-5, -10, 3, 7, -1]
    max_num = find_max_value(numbers)
    print(f"Max: {max_num}")

    # Bug 6: Missing return statement
    is_valid = check_password("short")
    print(f"Password valid: {is_valid}")

    # Bug 7: Returns wrong value
    original_price = 100
    final_price = calculate_discount(100, 20)
    print(f"Final price after 20% discount: {final_price}")


if __name__ == "__main__":
    main()
