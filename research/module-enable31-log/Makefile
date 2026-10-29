obj-m += dell-smm-hwmon-x17r1-enable31-log.o
dell-smm-hwmon-x17r1-enable31-log-objs := dell-smm-hwmon.o

KERNEL_RELEASE ?= $(shell uname -r)
KERNEL_BUILD ?= /lib/modules/$(KERNEL_RELEASE)/build

.PHONY: all
all:
	$(MAKE) -C $(KERNEL_BUILD) M=$(CURDIR) modules
