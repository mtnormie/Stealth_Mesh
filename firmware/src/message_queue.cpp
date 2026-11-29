#include "stealth_mesh.h"
#include <string.h>

bool EmbeddedMessageQueue::enqueue(const MeshFrame& frame) {
    if (count_ >= CAPACITY) {
        return false;
    }
    ring_[tail_] = frame;
    tail_ = (tail_ + 1) % CAPACITY;
    ++count_;
    return true;
}

bool EmbeddedMessageQueue::dequeue(MeshFrame& out_frame) {
    if (count_ == 0) {
        return false;
    }
    out_frame = ring_[head_];
    volatile uint8_t* p = reinterpret_cast<volatile uint8_t*>(&ring_[head_]);
    for (size_t i = 0; i < sizeof(MeshFrame); ++i) {
        p[i] = 0;
    }
    head_ = (head_ + 1) % CAPACITY;
    --count_;
    return true;
}

void EmbeddedMessageQueue::clear() {
    volatile uint8_t* p = reinterpret_cast<volatile uint8_t*>(ring_);
    for (size_t i = 0; i < sizeof(ring_); ++i) {
        p[i] = 0;
    }
    head_ = 0;
    tail_ = 0;
    count_ = 0;
}
