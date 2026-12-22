/*
The map browser's download bound on the host (port/xbox/browser/ce.h's
ce_download_fits, which ce.c's download asks before it writes each piece): a
download never grows past the size its list gave.
*/

#include <stdio.h>

#include "../browser/ce.h"

static int failures;

#define CHECK(condition) do { if (!(condition)) { failures++; \
	fprintf(stderr, "download_bound_test: line %d: %s\n", __LINE__, #condition); } } while (0)

int main(void)
{
	unsigned long done = 0, listed = 100000, pieces = 0;

	/* a download of the listed size, in pieces: every piece fits */
	while (done < listed)
	{
		unsigned long piece = listed - done < 1460 ? listed - done : 1460;

		CHECK(ce_download_fits(done, piece, listed));
		done += piece;
		pieces++;
	}
	CHECK(done == listed && pieces > 1);
	/* one byte more does not, nor anything after it */
	CHECK(!ce_download_fits(done, 1, listed));
	CHECK(!ce_download_fits(done + 1, 0, listed));
	CHECK(ce_download_fits(done, 0, listed));
	/* a piece that would pass the size is refused whole */
	CHECK(!ce_download_fits(listed - 10, 11, listed));
	CHECK(ce_download_fits(listed - 10, 10, listed));
	/* no size listed: nothing fits */
	CHECK(!ce_download_fits(0, 1, 0));
	/* sizes near the top of the range do not wrap */
	CHECK(!ce_download_fits(0xFFFFFFF0UL, 0x20UL, 0xFFFFFFF8UL));
	CHECK(ce_download_fits(0xFFFFFFF0UL, 0x8UL, 0xFFFFFFF8UL));
	CHECK(!ce_download_fits(8, ~0UL, 16));
	if (failures)
	{
		fprintf(stderr, "download_bound_test: %d failed\n", failures);
		return 1;
	}
	printf("download_bound_test: ok\n");
	return 0;
}
