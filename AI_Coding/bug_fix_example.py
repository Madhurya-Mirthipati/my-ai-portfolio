
# AI-Assisted Coding: Bug Identification and Fixing

# Original code containing a bug
numbers = [10, 20, 30, 40, 50]

total = 0

for i in range(1, len(numbers)):
    total = total + numbers[i]

print("Total:", total)

# Bug identified:
# The loop starts at index 1 instead of index 0.
# Therefore, the first number is skipped.

# Corrected code
total = 0

for i in range(0, len(numbers)):
    total = total + numbers[i]

print("Corrected Total:", total)
