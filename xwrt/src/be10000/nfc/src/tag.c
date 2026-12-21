// SPDX-License-Identifier: GPL-2.0-only
#include <errno.h>
#include <fcntl.h>
#include <glob.h>
#include <linux/i2c-dev.h>
#include <linux/i2c.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/file.h>
#include <sys/ioctl.h>
#include <unistd.h>

#define TAG_ADDRESS 0x54
#define BLOCK_SIZE 4
#define DATA_SIZE 1024

static int file_matches(const char *path, const char *expected)
{
	char data[64];
	FILE *file = fopen(path, "r");
	if (!file)
		return 0;
	size_t length = fread(data, 1, sizeof(data), file);
	fclose(file);
	size_t size = strlen(expected);
	return length > size && !memcmp(data, expected, size) &&
	       (data[size] == '\n' || data[size] == '\0');
}

static int open_tag(void)
{
	if (!file_matches("/tmp/sysinfo/board_name", "xiaomi,be10000"))
		return -1;

	glob_t devices = {0};
	int fd = -1;
	if (!glob("/sys/bus/i2c/devices/*-0054/of_node/compatible", 0, NULL, &devices)) {
		for (size_t i = 0; i < devices.gl_pathc; i++) {
			unsigned bus;
			const char *path = devices.gl_pathv[i];
			if (sscanf(path, "/sys/bus/i2c/devices/%u-0054/", &bus) != 1 ||
			    !file_matches(path, "miwifi,nfc"))
				continue;
			char device[32];
			snprintf(device, sizeof(device), "/dev/i2c-%u", bus);
			fd = open(device, O_RDWR | O_CLOEXEC);
			break;
		}
	}
	globfree(&devices);
	if (fd >= 0 && flock(fd, LOCK_EX) < 0) {
		close(fd);
		return -1;
	}
	return fd;
}

static int transfer(int fd, struct i2c_msg *messages, unsigned count)
{
	struct i2c_rdwr_ioctl_data request = { .msgs = messages, .nmsgs = count };
	for (unsigned attempt = 0; attempt < 4; attempt++) {
		if (ioctl(fd, I2C_RDWR, &request) == (int)count)
			return 0;
		usleep(10000);
	}
	return -1;
}

static int read_tag(int fd, unsigned block, uint8_t *data, unsigned length)
{
	uint8_t pointer[] = { block >> 8, block };
	struct i2c_msg messages[] = {
		{ .addr = TAG_ADDRESS, .buf = pointer, .len = sizeof(pointer) },
		{ .addr = TAG_ADDRESS, .buf = data, .len = length, .flags = I2C_M_RD },
	};
	return transfer(fd, messages, 2);
}

static int write_block(int fd, unsigned block, const uint8_t *data)
{
	uint8_t record[2 + BLOCK_SIZE] = { block >> 8, block };
	memcpy(record + 2, data, BLOCK_SIZE);
	struct i2c_msg message = { .addr = TAG_ADDRESS, .buf = record, .len = sizeof(record) };
	int result = transfer(fd, &message, 1);
	/* Allow the EEPROM write cycle to finish before accessing the tag again. */
	usleep(10000);
	return result;
}

static int publish(int fd, const uint8_t *message, size_t length, int verify)
{
	uint8_t current[DATA_SIZE], desired[DATA_SIZE] = {0};
	unsigned header = length < 255 ? 2 : 4;
	if (length > sizeof(desired) - header - 1)
		return -1;

	desired[0] = 0x03;
	desired[1] = length < 255 ? length : 0xff;
	if (header == 4) {
		desired[2] = length >> 8;
		desired[3] = length;
	}
	memcpy(desired + header, message, length);
	desired[header + length] = 0xfe;

	for (unsigned offset = 0; offset < sizeof(current); offset += 32)
		if (read_tag(fd, 1 + offset / BLOCK_SIZE, current + offset, 32) < 0)
			return -1;
	if (!memcmp(current, desired, sizeof(current)))
		return 0;
	if (verify)
		return -1;

	/* Publish an empty record while blocks are being updated. */
	const uint8_t empty[] = { 0x03, 0x00, 0xfe, 0x00 };
	if (write_block(fd, 1, empty) < 0)
		return -1;
	for (unsigned offset = BLOCK_SIZE; offset < sizeof(desired); offset += BLOCK_SIZE)
		if (memcmp(current + offset, desired + offset, BLOCK_SIZE) &&
		    write_block(fd, 1 + offset / BLOCK_SIZE, desired + offset) < 0)
			return -1;
	if (write_block(fd, 1, desired) < 0)
		return -1;
	for (unsigned offset = 0; offset < sizeof(current); offset += 32)
		if (read_tag(fd, 1 + offset / BLOCK_SIZE, current + offset, 32) < 0 ||
		    memcmp(current + offset, desired + offset, 32))
			return -1;
	return 0;
}

int main(int argc, char **argv)
{
	if (argc != 2 || (strcmp(argv[1], "status") && strcmp(argv[1], "write") &&
	                  strcmp(argv[1], "verify")))
		return 2;
	int fd = open_tag();
	uint8_t cc[BLOCK_SIZE];
	if (fd < 0 || read_tag(fd, 0, cc, sizeof(cc)) < 0 ||
	    cc[0] != 0xe1 || (cc[1] & 0xf0) != 0x40 || cc[2] != DATA_SIZE / 8) {
		fputs("Xiaomi BE10000 NFC tag unavailable or incompatible\n", stderr);
		return 1;
	}
	if (!strcmp(argv[1], "status"))
		return 0;

	uint8_t message[DATA_SIZE];
	size_t length = fread(message, 1, sizeof(message), stdin);
	if (ferror(stdin) || publish(fd, message, length, !strcmp(argv[1], "verify")) < 0) {
		fputs("Could not write or verify the NFC tag\n", stderr);
		return 1;
	}
	return 0;
}
