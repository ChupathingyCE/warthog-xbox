/*
The map browser's picture reader on the host (port/xbox/browser/dxt.c): a
picture is read only when its sides are within DXT_MAXIMUM_SIDE and its data
holds every block they ask for. Under AddressSanitizer a read past the data
stops the test.
*/

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../browser/dxt.h"

static int failures;

#define CHECK(condition) do { if (!(condition)) { failures++; \
	fprintf(stderr, "dxt_test: line %d: %s\n", __LINE__, #condition); } } while (0)

static void put32(unsigned char *p, unsigned long value)
{
	p[0] = (unsigned char)value;
	p[1] = (unsigned char)(value >> 8);
	p[2] = (unsigned char)(value >> 16);
	p[3] = (unsigned char)(value >> 24);
}

/* a dds of size bytes (its own allocation, so a read past it is caught)
that says it is width x height */
static unsigned char *dds(unsigned long size, unsigned long width, unsigned long height)
{
	unsigned char *data = calloc(1, size);

	if (!data)
		exit(2);
	if (size >= 128)
	{
		memcpy(data, "DDS ", 4);
		put32(data + 12, height);
		put32(data + 16, width);
		memcpy(data + 84, "DXT1", 4);
	}
	return data;
}

int main(void)
{
	static uint32_t out[120 * 90];
	unsigned char *data;
	int w = 0, h = 0;

	/* a whole 64x32 picture */
	data = dds(128 + 16 * 8 * 8, 64, 32);
	memset(data + 128, 0xFF, 16 * 8 * 8);
	CHECK(dxt_thumbnail(data, 128 + 16 * 8 * 8, out, 120, 90) == 1);
	CHECK(dxt_picture(data, 128 + 16 * 8 * 8, out, 120, 90, &w, &h) == 1);
	CHECK(w > 0 && w <= 120 && h > 0 && h <= 90);
	/* the same, a block short */
	CHECK(dxt_thumbnail(data, 128 + 16 * 8 * 8 - 8, out, 120, 90) == 0);
	free(data);
	/* the largest side is read, one more is not */
	data = dds(128 + (DXT_MAXIMUM_SIDE / 4) * 8, DXT_MAXIMUM_SIDE, 4);
	CHECK(dxt_thumbnail(data, 128 + (DXT_MAXIMUM_SIDE / 4) * 8, out, 120, 90) == 1);
	free(data);
	data = dds(128 + (DXT_MAXIMUM_SIDE / 4 + 1) * 8, DXT_MAXIMUM_SIDE + 4, 4);
	CHECK(dxt_thumbnail(data, 128 + (DXT_MAXIMUM_SIDE / 4 + 1) * 8, out, 120, 90) == 0);
	free(data);
	/* sides whose block count does not fit 32 bits: a small file is not
	taken for a whole picture */
	data = dds(136, 0x10000UL, 0x10000UL);
	CHECK(dxt_thumbnail(data, 136, out, 120, 90) == 0);
	CHECK(dxt_picture(data, 136, out, 120, 90, &w, &h) == 0);
	free(data);
	data = dds(136, 0xFFFFFFFCUL, 0xFFFFFFFCUL);
	CHECK(dxt_thumbnail(data, 136, out, 120, 90) == 0);
	free(data);
	data = dds(136, 0x80000000UL, 8);
	CHECK(dxt_picture(data, 136, out, 120, 90, &w, &h) == 0);
	free(data);
	/* not a dxt1 dds, or shorter than a header */
	data = dds(127, 4, 4);
	CHECK(dxt_thumbnail(data, 127, out, 120, 90) == 0);
	free(data);
	if (failures)
	{
		fprintf(stderr, "dxt_test: %d failed\n", failures);
		return 1;
	}
	printf("dxt_test: ok\n");
	return 0;
}
