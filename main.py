
from time import perf_counter
from random import Random
import sys

POLY_MSB = 0xD5  # x^8 + x^7 + x^6 + x^4 + x^2 + 1 (normal, MSB-first)
POLY_LSB = 0xAB
INIT = 0x00
K_BITS = 1000
K_BYTES = K_BITS // 8


def reflect8(value: int) -> int:
    """Відбиває біти в 8-бітному значенні"""
    x = 0
    for _ in range(8):
        x = (x << 1) | (value & 1)
        value >>= 1
    return x


def gen_random_msg_bytes(n_bytes: int, rnd: Random) -> bytes:
    """Генерує випадкове повідомлення з n_bytes байт"""
    return bytes(rnd.getrandbits(8) for _ in range(n_bytes))


# ============================================================================
# 1) Простий послідовний алгоритм (MSB-first, bitwise)
# ============================================================================
def crc8_msb_bitwise(data: bytes, poly: int = POLY_MSB, init: int = INIT) -> int:
    """
    Обчислює CRC-8 обробляючи біти від старшого до молодшого.
    Найпростіший, але найповільніший метод.
    """
    crc = init & 0xFF
    for b in data:
        crc ^= b
        for _ in range(8):
            if crc & 0x80:  # перевіряємо старший біт
                crc = ((crc << 1) ^ poly) & 0xFF
            else:
                crc = (crc << 1) & 0xFF
    return crc & 0xFF


# ============================================================================
# Допоміжні функції для побудови таблиць
# ============================================================================
def build_table_msb(poly: int = POLY_MSB):
    """Будує таблицю для табличного MSB-first алгоритму"""
    tbl = []
    for i in range(256):
        c = i
        for _ in range(8):
            c = ((c << 1) ^ poly) & 0xFF if (c & 0x80) else ((c << 1) & 0xFF)
        tbl.append(c)
    return tbl


def build_table_lsb(poly_reflected: int = POLY_LSB):
    """Будує таблицю для табличного LSB-first алгоритму"""
    tbl = []
    for i in range(256):
        c = i
        for _ in range(8):
            c = ((c >> 1) ^ poly_reflected) & 0xFF if (c & 1) else ((c >> 1) & 0xFF)
        tbl.append(c)
    return tbl


# ============================================================================
# 2) Табличний алгоритм (MSB-first, table-driven)
# ============================================================================
def crc8_msb_table(data: bytes, table, init: int = INIT) -> int:
    """
    Обчислює CRC-8 використовуючи попередньо обчислену таблицю.
    Значно швидше ніж побітова обробка.
    """
    crc = init & 0xFF
    for b in data:
        crc = table[(crc ^ b) & 0xFF]
    return crc & 0xFF


# ============================================================================
# 3) Дзеркальний послідовний алгоритм (LSB-first, bitwise)
# ============================================================================
def crc8_lsb_bitwise(data: bytes, poly_reflected: int = POLY_LSB, init: int = INIT) -> int:
    """
    Обчислює CRC-8 обробляючи біти від молодшого до старшого.
    Включає input/output reflection для еквівалентності з MSB-first.
    """
    crc = init & 0xFF
    for b in data:
        crc ^= reflect8(b)  # відбиваємо вхідний байт
        for _ in range(8):
            if crc & 1:  # перевіряємо молодший біт
                crc = ((crc >> 1) ^ poly_reflected) & 0xFF
            else:
                crc = (crc >> 1) & 0xFF
    return reflect8(crc)  # відбиваємо вихідний результат


# ============================================================================
# 4) Дзеркальний табличний алгоритм (LSB-first, table-driven)
# ============================================================================
def crc8_lsb_table(data: bytes, table, init: int = INIT) -> int:
    """
    Табличний варіант дзеркального алгоритму.
    Включає input/output reflection для еквівалентності з MSB-first.
    """
    crc = init & 0xFF
    for b in data:
        crc = table[(crc ^ reflect8(b)) & 0xFF]  # відбиваємо вхідний байт
    return reflect8(crc)  # відбиваємо вихідний результат



# ============================================================================
# Допоміжні функції для бенчмаркінгу
# ============================================================================
def benchmark(func, messages):
    """Вимірює середній час виконання функції на наборі повідомлень"""
    t0 = perf_counter()
    res = 0
    for m in messages:
        res ^= func(m)  # prevent dead-code elimination
    dt = perf_counter() - t0
    return dt / len(messages), res & 0xFF


def sizeof_table_bytes(table) -> int:
    """Приблизна оцінка пам'яті, що займає таблиця в Python"""
    return sys.getsizeof(table) + sum(sys.getsizeof(x) for x in table)


# ============================================================================
# Тести коректності
# ============================================================================
def self_test():
    """
    Перевіряє коректність усіх реалізацій на еталонному рядку "123456789".
    Для CRC-8/DVB-S2 очікується результат 0xBC.
    """
    msg = b"123456789"
    t_msb = build_table_msb(POLY_MSB)
    t_lsb = build_table_lsb(POLY_LSB)

    a = crc8_msb_bitwise(msg)
    b = crc8_msb_table(msg, t_msb)
    c = crc8_lsb_bitwise(msg)
    d = crc8_lsb_table(msg, t_lsb)


    print(f"Перевірка на рядку '123456789':")
    print(f"  MSB bitwise:      0x{a:02X} (очікується 0xBC)")
    print(f"  MSB table:        0x{b:02X} (очікується 0xBC)")
    print(f"  LSB bitwise:      0x{c:02X} (очікується 0xBC)")
    print(f"  LSB table:        0x{d:02X} (очікується 0xBC)")


    assert a == b == c == d == 0xBC, f"Помилка: ({a:02X}, {b:02X}, {c:02X}, {d:02X})"
    print("✓ Усі тести пройдено успішно!\n")


# ============================================================================
# Головна функція
# ============================================================================
def main():
    print("=" * 70)
    print("Лабораторна робота: CRC-8/DVB-S2")
    print("Поліном: x^8 + x^7 + x^6 + x^4 + x^2 + 1 (0xD5)")
    print("=" * 70)
    print()

    # Виконуємо тести коректності
    self_test()

    # Генеруємо випадкові повідомлення для бенчмаркінгу
    N = int(sys.argv[1]) if len(sys.argv) > 1 else 20000
    print(f"Генерація {N} випадкових повідомлень по {K_BITS} біт ({K_BYTES} байт)...")

    rnd = Random(0)  # фіксований seed для відтворюваності
    messages = [gen_random_msg_bytes(K_BYTES, rnd) for _ in range(N)]

    # Будуємо таблиці
    tbl_msb = build_table_msb(POLY_MSB)
    tbl_lsb = build_table_lsb(POLY_LSB)

    # Перевіряємо, що всі алгоритми дають однаковий результат
    ref_crc = crc8_msb_bitwise(messages[0])
    assert ref_crc == crc8_msb_table(messages[0], tbl_msb)
    assert ref_crc == crc8_lsb_bitwise(messages[0])
    assert ref_crc == crc8_lsb_table(messages[0], tbl_lsb)

    print("✓ Перевірка узгодженості всіх алгоритмів пройдена\n")

    # Вимірюємо продуктивність
    print("Вимірювання продуктивності...")
    avg_msb_bit, _ = benchmark(crc8_msb_bitwise, messages)
    avg_msb_tab, _ = benchmark(lambda m: crc8_msb_table(m, tbl_msb), messages)
    avg_lsb_bit, _ = benchmark(crc8_lsb_bitwise, messages)
    avg_lsb_tab, _ = benchmark(lambda m: crc8_lsb_table(m, tbl_lsb), messages)


    # Виводимо результати
    print("\n" + "=" * 70)
    print("РЕЗУЛЬТАТИ БЕНЧМАРКУ")
    print("=" * 70)
    print(f"Довжина повідомлення: {K_BITS} біт ({K_BYTES} байт)")
    print(f"Кількість експериментів: {N}")
    print()
    print("Середній час обчислення CRC на одне повідомлення:")
    print(f"  1) MSB-first послідовний (bitwise):    {avg_msb_bit:.9f} с")
    print(f"  2) MSB-first табличний (table-driven):  {avg_msb_tab:.9f} с")
    print(f"  3) LSB-first послідовний (reflected):   {avg_lsb_bit:.9f} с")
    print(f"  4) LSB-first табличний (reflected):     {avg_lsb_tab:.9f} с")

    print()

    # Обчислюємо прискорення табличних методів
    speedup_msb = avg_msb_bit / avg_msb_tab
    speedup_lsb = avg_lsb_bit / avg_lsb_tab
    print(f"Прискорення табличного MSB vs послідовного MSB: {speedup_msb:.2f}x")
    print(f"Прискорення табличного LSB vs послідовного LSB: {speedup_lsb:.2f}x")
    print()

    # Оцінка пам'яті
    print("Ресурсна складність (пам'ять):")
    print(f"  MSB таблиця: {sizeof_table_bytes(tbl_msb)} байт (256 елементів)")
    print(f"  LSB таблиця: {sizeof_table_bytes(tbl_lsb)} байт (256 елементів)")
    print()




if __name__ == "__main__":
    main()
