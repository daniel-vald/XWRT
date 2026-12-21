// SPDX-License-Identifier: GPL-2.0-only
/* Discover an uplink on a detached port without requesting an address or PPP session. */
#include <arpa/inet.h>
#include <errno.h>
#include <linux/if_ether.h>
#include <linux/if_packet.h>
#include <net/if.h>
#include <poll.h>
#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/random.h>
#include <time.h>
#include <unistd.h>

#define DHCP_COOKIE 0x63825363
#define DHCP_FIXED  240
#define PPPOE_HDR   6

static unsigned read16(const uint8_t *p)
{
	return (p[0] << 8) | p[1];
}

static void write16(uint8_t *p, unsigned value)
{
	p[0] = value >> 8;
	p[1] = value;
}

static unsigned ip_checksum(const uint8_t *p, size_t length)
{
	unsigned sum = 0;
	for (size_t i = 0; i < length; i += 2)
		sum += read16(p + i);
	while (sum >> 16)
		sum = (sum & 0xffff) + (sum >> 16);
	return ~sum & 0xffff;
}

static size_t dhcp_discover(uint8_t *packet, const uint8_t *mac, const uint32_t *id)
{
	uint8_t *udp = packet + 20;
	uint8_t *dhcp = udp + 8;
	uint32_t cookie = htonl(DHCP_COOKIE);
	const uint8_t options[] = { 53, 1, 1, 255 };
	const size_t length = 20 + 8 + 300;

	packet[0] = 0x45;
	packet[8] = 64;
	packet[9] = IPPROTO_UDP;
	memset(packet + 16, 0xff, 4);
	write16(packet + 2, length);
	write16(packet + 10, ip_checksum(packet, 20));
	write16(udp, 68);
	write16(udp + 2, 67);
	write16(udp + 4, length - 20);
	dhcp[0] = 1;
	dhcp[1] = 1;
	dhcp[2] = ETH_ALEN;
	memcpy(dhcp + 4, id, sizeof(*id));
	dhcp[10] = 0x80;
	memcpy(dhcp + 28, mac, ETH_ALEN);
	memcpy(dhcp + 236, &cookie, sizeof(cookie));
	memcpy(dhcp + DHCP_FIXED, options, sizeof(options));
	return length;
}

static bool dhcp_offer(const uint8_t *packet, size_t length, const uint8_t *mac, const uint32_t *id)
{
	if (length < 20 || packet[0] >> 4 != 4 || packet[9] != IPPROTO_UDP ||
	    (read16(packet + 6) & 0x3fff))
		return false;
	size_t header = (packet[0] & 15) * 4;
	size_t total = read16(packet + 2);
	if (header < 20 || total > length || total < header + 8 + DHCP_FIXED)
		return false;
	const uint8_t *udp = packet + header;
	size_t udp_length = read16(udp + 4);
	if (read16(udp) != 67 || read16(udp + 2) != 68 ||
	    udp_length < 8 + DHCP_FIXED || udp_length > total - header)
		return false;
	const uint8_t *dhcp = udp + 8;
	uint32_t cookie = htonl(DHCP_COOKIE);
	const uint8_t zero[] = { 0, 0, 0, 0 };
	if (dhcp[0] != 2 || dhcp[1] != 1 || dhcp[2] != ETH_ALEN ||
	    memcmp(dhcp + 4, id, sizeof(*id)) || memcmp(dhcp + 28, mac, ETH_ALEN) ||
	    memcmp(dhcp + 236, &cookie, sizeof(cookie)) || !memcmp(dhcp + 16, zero, sizeof(zero)))
		return false;

	bool offer = false, server = false;
	for (size_t i = DHCP_FIXED; i < udp_length - 8;) {
		uint8_t type = dhcp[i++];
		if (type == 255)
			return offer && server;
		if (type == 0)
			continue;
		if (i >= udp_length - 8)
			return false;
		unsigned size = dhcp[i++];
		if (size > udp_length - 8 - i)
			return false;
		if (type == 53)
			offer = size == 1 && dhcp[i] == 2;
		if (type == 54)
			server = size == 4 && memcmp(dhcp + i, zero, sizeof(zero));
		i += size;
	}
	return false;
}

static size_t padi(uint8_t *packet, const uint32_t *id)
{
	const uint8_t header[] = { 0x11, 0x09, 0, 0, 0, 12, 1, 1, 0, 0, 1, 3, 0, 4 };
	memcpy(packet, header, sizeof(header));
	memcpy(packet + sizeof(header), id, sizeof(*id));
	return sizeof(header) + sizeof(*id);
}

static bool pado(const uint8_t *packet, size_t length, const uint32_t *id)
{
	if (length < PPPOE_HDR || packet[0] != 0x11 || packet[1] != 0x07 ||
	    read16(packet + 2) || read16(packet + 4) > length - PPPOE_HDR)
		return false;

	bool service = false, concentrator = false, host = false;
	size_t end = PPPOE_HDR + read16(packet + 4);
	for (size_t i = PPPOE_HDR; i < end;) {
		if (end - i < 4)
			return false;
		unsigned type = read16(packet + i);
		unsigned size = read16(packet + i + 2);
		i += 4;
		if (size > end - i)
			return false;
		switch (type) {
		case 0x0101: service = true; break;
		case 0x0102: concentrator = size > 0; break;
		case 0x0103: host = size == sizeof(*id) && !memcmp(packet + i, id, size); break;
		case 0x0201: case 0x0202: case 0x0203: return false;
		}
		i += size;
	}
	return service && concentrator && host;
}

static int64_t milliseconds(void)
{
	struct timespec now;
	clock_gettime(CLOCK_MONOTONIC, &now);
	return (int64_t) now.tv_sec * 1000 + now.tv_nsec / 1000000;
}

int main(int argc, char **argv)
{
	/* A timeout is 1. Local errors are 2 and must never classify the port as LAN. */
	if (argc != 3 || strlen(argv[1]) >= IFNAMSIZ)
		return 2;
	bool dhcp = !strcmp(argv[2], "dhcp");
	if (!dhcp && strcmp(argv[2], "pppoe"))
		return 2;

	struct ifreq ifr = {0};
	struct sockaddr_ll address = {
		.sll_family = AF_PACKET,
		.sll_protocol = htons(dhcp ? ETH_P_IP : ETH_P_PPP_DISC),
		.sll_ifindex = if_nametoindex(argv[1]),
		.sll_halen = ETH_ALEN,
		.sll_addr = { 255, 255, 255, 255, 255, 255 }
	};
	uint32_t id;
	int fd = socket(AF_PACKET, SOCK_DGRAM | SOCK_CLOEXEC, address.sll_protocol);
	if (fd < 0 || !address.sll_ifindex)
		return 2;
	strcpy(ifr.ifr_name, argv[1]);
	if (bind(fd, (struct sockaddr *)&address, sizeof(address)) < 0 ||
	    ioctl(fd, SIOCGIFHWADDR, &ifr) < 0 ||
	    getrandom(&id, sizeof(id), 0) != sizeof(id))
		return 2;

	uint8_t mac[ETH_ALEN], lan_mac[ETH_ALEN];
	memcpy(mac, ifr.ifr_hwaddr.sa_data, ETH_ALEN);
	strcpy(ifr.ifr_name, "br-lan");
	bool has_lan_mac = !ioctl(fd, SIOCGIFHWADDR, &ifr);
	if (has_lan_mac)
		memcpy(lan_mac, ifr.ifr_hwaddr.sa_data, ETH_ALEN);
	uint8_t request[328] = {0}, reply[1600];
	size_t length = dhcp ? dhcp_discover(request, mac, &id) : padi(request, &id);
	struct pollfd poller = { .fd = fd, .events = POLLIN };

	for (int attempt = 0; attempt < 11; attempt++) {
		if (sendto(fd, request, length, 0, (struct sockaddr *)&address, sizeof(address)) < 0)
			return 2;
		int64_t deadline = milliseconds() + 3000;
		for (int64_t left; (left = deadline - milliseconds()) > 0;) {
			int ready = poll(&poller, 1, left);
			if (ready < 0 && errno == EINTR)
				continue;
			if (ready < 0 || (ready > 0 && !(poller.revents & POLLIN)))
				return 2;
			if (!ready)
				break;
			struct sockaddr_ll from;
			socklen_t from_size = sizeof(from);
			ssize_t received = recvfrom(fd, reply, sizeof(reply), MSG_DONTWAIT,
						    (struct sockaddr *)&from, &from_size);
			if (received <= 0 || from.sll_pkttype == PACKET_OUTGOING ||
			    (has_lan_mac && from.sll_halen == ETH_ALEN &&
			     !memcmp(from.sll_addr, lan_mac, ETH_ALEN)))
				continue;
			if (dhcp ? dhcp_offer(reply, received, mac, &id) : pado(reply, received, &id))
				return 0;
		}
	}
	return 1;
}
