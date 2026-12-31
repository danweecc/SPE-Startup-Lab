#ifndef LAB_PORT_H
#define LAB_PORT_H
#include <stddef.h>

typedef struct Port Port;
/* One blocking stream. Use socket://127.0.0.1:17332 or a serial device.
   Serial mode uses 8N1. The baud argument is ignored for TCP. */
Port *port_open(const char *device, unsigned baud);
/* Return bytes transferred, 0 for timeout/EOF, or -1 on error.
   Short reads and writes are possible. */
int port_read(Port *p, void *buf, size_t size);
int port_write(Port *p, const void *buf, size_t size);
void port_close(Port *p);
#endif
