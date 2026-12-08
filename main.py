import pygame

W, H = 960, 540
FLOOR_Y = 460
GRAVITY = 2200.0

class Blob:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.vy = 0.0
        self.radius = 28
        self.on_ground = False

    def update(self, dt):
        self.vy += GRAVITY * dt
        self.y += self.vy * dt
        if self.y >= FLOOR_Y:
            self.y = FLOOR_Y
            self.vy = 0.0
            self.on_ground = True
        else:
            self.on_ground = False

    def draw(self, surf):
        r = self.radius
        rect = pygame.Rect(0, 0, r * 2, r * 2)
        rect.midbottom = (self.x, self.y)
        pygame.draw.ellipse(surf, (120, 230, 140), rect)


def main():
    pygame.init()
    screen = pygame.display.set_mode((W, H))
    pygame.display.set_caption("Slime Bouncer")
    clock = pygame.time.Clock()

    blob = Blob(W // 2, 100)

    running = True
    while running:
        dt = min(clock.tick(60) / 1000.0, 1 / 30)

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                running = False

        blob.update(dt)
        screen.fill((24, 20, 40))
        pygame.draw.rect(screen, (60, 50, 90), (0, FLOOR_Y, W, H - FLOOR_Y))
        blob.draw(screen)
        pygame.display.flip()

    pygame.quit()

if __name__ == "__main__":
    main()
