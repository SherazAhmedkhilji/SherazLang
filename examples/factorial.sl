func factorial(int n) -> int {
    if (n <= 1) { return 1; }
    return n * factorial(n - 1);
}
int x = 2 + 3;
print(factorial(x));
