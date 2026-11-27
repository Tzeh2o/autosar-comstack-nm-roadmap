/* ============================================================================
 * Lab 1 — Signal packing and unpacking (what AUTOSAR COM does internally)
 * ----------------------------------------------------------------------------
 * Build:   gcc -std=c99 -Wall -Wextra -o signal_packing signal_packing.c
 *          (or any C99 compiler: clang, MSVC "cl signal_packing.c")
 * Run:     ./signal_packing
 *
 * Bit numbering used here (same as DBC files):
 *   bit position = byte_index * 8 + bit_in_byte,  bit_in_byte 0 = LSB.
 *   Intel  (little endian): start bit = position of the signal's LSB,
 *                           following bits go to higher positions.
 *   Motorola (big endian):  start bit = position of the signal's MSB,
 *                           following bits go down inside the byte, then
 *                           continue at bit 7 of the NEXT byte ("sawtooth").
 *
 * The layout reproduces Figure 9.1 of the roadmap (Chapter 09 — COM).
 * A Python reference implementation with identical test vectors is in
 * signal_packing.py — use it to check your own C solution.
 * ========================================================================== */
#include <stdint.h>
#include <stdio.h>
#include <string.h>

typedef enum { SIG_INTEL = 0, SIG_MOTOROLA = 1 } Sig_ByteOrderType;

typedef struct {
    const char       *name;
    uint16_t          startBit;   /* DBC convention (see header)        */
    uint8_t           length;     /* 1..64 bits                          */
    Sig_ByteOrderType byteOrder;
    uint8_t           isSigned;
    double            factor;
    double            offset;
} Sig_DescType;

/* ---------- bit helpers --------------------------------------------------- */
static uint8_t Sig_GetBit(const uint8_t *data, uint16_t pos)
{
    return (uint8_t)((data[pos >> 3] >> (pos & 7u)) & 1u);
}

static void Sig_SetBit(uint8_t *data, uint16_t pos, uint8_t value)
{
    uint8_t mask = (uint8_t)(1u << (pos & 7u));
    if (value != 0u) {
        data[pos >> 3] = (uint8_t)(data[pos >> 3] | mask);
    } else {
        data[pos >> 3] = (uint8_t)(data[pos >> 3] & (uint8_t)~mask);
    }
}

/* Motorola: next (less significant) bit position after 'pos' */
static uint16_t Sig_MotorolaNext(uint16_t pos)
{
    return ((pos & 7u) == 0u) ? (uint16_t)(pos + 15u) : (uint16_t)(pos - 1u);
}

/* ---------- unpack / pack ------------------------------------------------- */
uint64_t Sig_Unpack(const uint8_t *data, const Sig_DescType *s)
{
    uint64_t raw = 0u;
    uint16_t pos = s->startBit;
    uint8_t  i;

    if (s->byteOrder == SIG_INTEL) {
        for (i = 0u; i < s->length; i++) {
            raw |= ((uint64_t)Sig_GetBit(data, (uint16_t)(s->startBit + i))) << i;
        }
    } else {
        for (i = 0u; i < s->length; i++) {           /* MSB first */
            raw = (raw << 1) | Sig_GetBit(data, pos);
            pos = Sig_MotorolaNext(pos);
        }
    }
    return raw;
}

void Sig_Pack(uint8_t *data, const Sig_DescType *s, uint64_t raw)
{
    uint16_t pos = s->startBit;
    uint8_t  i;

    if (s->byteOrder == SIG_INTEL) {
        for (i = 0u; i < s->length; i++) {
            Sig_SetBit(data, (uint16_t)(s->startBit + i), (uint8_t)((raw >> i) & 1u));
        }
    } else {
        for (i = s->length; i > 0u; i--) {           /* MSB first */
            Sig_SetBit(data, pos, (uint8_t)((raw >> (i - 1u)) & 1u));
            pos = Sig_MotorolaNext(pos);
        }
    }
}

/* Interpret 'raw' as a two's complement number of 'length' bits */
int64_t Sig_SignExtend(uint64_t raw, uint8_t length)
{
    if ((length < 64u) && (((raw >> (length - 1u)) & 1u) != 0u)) {
        raw |= ~((((uint64_t)1u) << length) - 1u);
    }
    return (int64_t)raw;
}

double Sig_ToPhysical(const Sig_DescType *s, uint64_t raw)
{
    double v = s->isSigned ? (double)Sig_SignExtend(raw, s->length) : (double)raw;
    return v * s->factor + s->offset;
}

/* ---------- self test ----------------------------------------------------- */
static int g_fail = 0;

static void Check(const char *what, uint64_t got, uint64_t exp)
{
    printf("  %-34s got 0x%llX  expected 0x%llX  %s\n", what,
           (unsigned long long)got, (unsigned long long)exp, (got == exp) ? "PASS" : "FAIL");
    if (got != exp) { g_fail++; }
}

static void PrintFrame(const char *title, const uint8_t *d, uint8_t len)
{
    uint8_t i;
    printf("%s", title);
    for (i = 0u; i < len; i++) { printf(" %02X", d[i]); }
    printf("\n");
}

int main(void)
{
    /* Signals of the 8-byte I-PDU shown in Figure 9.1 */
    const Sig_DescType gear     = { "Gear",        0u, 4u,  SIG_INTEL,    0u, 1.0,   0.0 };
    const Sig_DescType gearUb   = { "Gear_UB",     7u, 1u,  SIG_INTEL,    0u, 1.0,   0.0 };
    const Sig_DescType engSpeed = { "EngSpeed",    8u, 16u, SIG_INTEL,    0u, 0.25,  0.0 };
    const Sig_DescType torque   = { "Torque",     27u, 12u, SIG_MOTOROLA, 0u, 0.5, -500.0 };
    const Sig_DescType coolant  = { "CoolantTemp",40u, 8u,  SIG_INTEL,    0u, 1.0, -40.0 };
    const Sig_DescType counter  = { "AliveCnt",   56u, 4u,  SIG_INTEL,    0u, 1.0,   0.0 };
    /* A signed signal in a second buffer */
    const Sig_DescType accel    = { "LongAccel",   0u, 12u, SIG_INTEL,    1u, 0.01,  0.0 };

    uint8_t pdu[8];
    uint8_t pdu2[8];
    const uint8_t expected[8] = { 0x85, 0x34, 0x12, 0x0A, 0xBC, 0x7B, 0x00, 0x03 };

    memset(pdu, 0, sizeof(pdu));
    memset(pdu2, 0, sizeof(pdu2));

    printf("Lab 1 - signal packing\n\n");

    Sig_Pack(pdu, &gear,     5u);
    Sig_Pack(pdu, &gearUb,   1u);
    Sig_Pack(pdu, &engSpeed, 0x1234u);   /* 4660 * 0.25 = 1165 rpm      */
    Sig_Pack(pdu, &torque,   0xABCu);    /* 2748 * 0.5 - 500 = 874 Nm    */
    Sig_Pack(pdu, &coolant,  0x7Bu);     /* 123 - 40 = 83 degC           */
    Sig_Pack(pdu, &counter,  3u);

    PrintFrame("Packed I-PDU  :", pdu, 8u);
    PrintFrame("Expected      :", expected, 8u);
    Check("whole frame matches", (uint64_t)(memcmp(pdu, expected, 8u) == 0), 1u);

    printf("\nUnpack:\n");
    Check("Gear",        Sig_Unpack(pdu, &gear),     5u);
    Check("Gear_UB",     Sig_Unpack(pdu, &gearUb),   1u);
    Check("EngSpeed",    Sig_Unpack(pdu, &engSpeed), 0x1234u);
    Check("Torque (Motorola)", Sig_Unpack(pdu, &torque), 0xABCu);
    Check("CoolantTemp", Sig_Unpack(pdu, &coolant),  0x7Bu);
    Check("AliveCnt",    Sig_Unpack(pdu, &counter),  3u);

    printf("\nPhysical values:\n");
    printf("  EngSpeed    = %.2f rpm\n",  Sig_ToPhysical(&engSpeed, Sig_Unpack(pdu, &engSpeed)));
    printf("  Torque      = %.1f Nm\n",   Sig_ToPhysical(&torque,   Sig_Unpack(pdu, &torque)));
    printf("  CoolantTemp = %.0f degC\n", Sig_ToPhysical(&coolant,  Sig_Unpack(pdu, &coolant)));

    printf("\nSigned signal:\n");
    Sig_Pack(pdu2, &accel, (uint64_t)(-100) & 0xFFFu);   /* -1.00 m/s^2 */
    PrintFrame("  LongAccel PDU:", pdu2, 2u);
    Check("raw 12-bit two's complement", Sig_Unpack(pdu2, &accel), 0xF9Cu);
    printf("  physical = %.2f m/s^2\n", Sig_ToPhysical(&accel, Sig_Unpack(pdu2, &accel)));

    printf("\n%s (%d failure%s)\n", g_fail ? "SOME TESTS FAILED" : "ALL TESTS PASSED", g_fail, g_fail == 1 ? "" : "s");

    /* -------------------------------------------------------------------
     * Exercises
     *  1. Add a 10-bit Motorola signal with start bit 52 and check which
     *     bytes/bits it occupies. Draw it on paper first!
     *  2. Implement update-bit handling: pack sets the UB, a "transmit"
     *     function clears it (like COM after transmission).
     *  3. Add a signal group with a shadow buffer and an atomic copy.
     *  4. Compare your results with python + cantools on a DBC file.
     * ------------------------------------------------------------------- */
    return g_fail ? 1 : 0;
}
