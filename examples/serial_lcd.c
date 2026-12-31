#include "port.h"
#include <stdio.h>
#include <stdlib.h>

static int lcd(Port *port) {
    const unsigned char query[] = {0x55,0x55,0x55,0x55,0x55,1,0x80,0x80};
    unsigned char frame[371];
    size_t pos = 0;
    while (pos < sizeof query) {
        int n = port_write(port, query + pos, sizeof query - pos);
        if (n <= 0) return 0;
        pos += n;
    }
    pos = 0;
    while (pos < sizeof frame) {
        int n = port_read(port, frame + pos, sizeof frame - pos);
        if (n <= 0) return 0;
        pos += n;
    }
    unsigned sum = 0;
    for (int i=7; i<369; ++i) sum += frame[i];
    if (frame[0]!=0xaa || frame[1]!=0xaa || frame[2]!=0xaa ||
        (sum & 65535u) != (frame[369] | ((unsigned)frame[370] << 8))) return 0;
    printf("Verified LCD, first row");
    for (int i=9; i<49; ++i) printf(" %02x", (unsigned)frame[i]);
    puts("");
    return 1;
}

int main(int argc, char **argv) {
    const char *device = argc > 1 ? argv[1] : "socket://127.0.0.1:17332";
    unsigned baud = argc > 2 ? (unsigned)strtoul(argv[2], NULL, 10) : 9600;
    Port *port = port_open(device, baud);
    if (!port) { fprintf(stderr, "Cannot open %s\n", device); return 1; }
    int ok = lcd(port);
    port_close(port);
    if (!ok) fprintf(stderr, "LCD timeout, disconnect or invalid frame\n");
    return ok ? 0 : 1;
}
