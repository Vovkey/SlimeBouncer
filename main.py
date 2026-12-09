import pygame

W, H = 960, 540
FLOOR_Y = 460
GRAVITY = 2200.0
MIN_JUMP = 500.0
MAX_JUMP = 1100.0
MAX_CHARGE = 0.6

SPRING_K = 400.0
SPRING_D = 12.0

class Blob:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.vy = 0.0
        self.radius = 28
        self.on_ground = False
        self.charge = 0.0
        self.sx = 1.0
        self.sy = 1.0
        self.vsx = 0.0
        self.vsy = 0.0

    def handle_jump(self, holding, dt):
        if self.on_ground and holding:
            self.charge = min(self.charge + dt, MAX_CHARGE)
        elif self.charge > 0:
            if self.on_ground:
                t = self.charge / MAX_CHARGE
                self.vy = -(MIN_JUMP + (MAX_JUMP - MIN_JUMP) * t)
            self.charge = 0.0

    def update(self, dt):
        self.vy += GRAVITY * dt
        self.y += self.vy * dt
        if self.y >= FLOOR_Y:
            self.y = FLOOR_Y
            self.vy = 0.0
            self.on_ground = True
        else:
            self.on_ground = False

    def update_squash(self, dt):
        if self.on_ground:
            t = self.charge / MAX_CHARGE
            target_y = 1.0 - 0.35 * t
        else:
            target_y = 1.0 + min(abs(self.vy) / 2500.0, 0.35)
        target_x = 1.0 / target_y

        self.vsx += (SPRING_K * (target_x - self.sx) - SPRING_D * self.vsx) * dt
        self.sx += self.vsx * dt
        self.vsy += (SPRING_K * (target_y - self.sy) - SPRING_D * self.vsy) * dt
        self.sy += self.vsy * dt

    def draw(self, surf):
        w = int(self.radius * 2 * self.sx)
        h = int(self.radius * 2 * self.sy)
        rect = pygame.Rect(0, 0, w, h)
        rect.midbottom = (self.x, self.y)
        pygame.draw.ellipse(surf, (120, 230, 140), rect)

    def draw_charge_bar(self, surf):
        if self.charge <= 0:
            return
        t = self.charge / MAX_CHARGE
        w, h = 60, 8
        x = self.x - w // 2
        y = self.y - self.radius * 2 - 20
        pygame.draw.rect(surf, (50, 45, 80), (x, y, w, h), border_radius=4)
        color = (255, 220 - int(120 * t), 80)
        pygame.draw.rect(surf, color, (x, y, int(w * t), h), border_radius=4)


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


        holding = pygame.key.get_pressed()[pygame.K_SPACE]
        blob.handle_jump(holding, dt)
        blob.update(dt)
        blob.update_squash(dt)
        screen.fill((24, 20, 40))
        pygame.draw.rect(screen, (60, 50, 90), (0, FLOOR_Y, W, H - FLOOR_Y))
        blob.draw(screen)
        blob.draw_charge_bar(screen)

        pygame.display.flip()

    pygame.quit()

if __name__ == "__main__":
    main()
