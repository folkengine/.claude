pub struct Tide { pub height_mm: i32 }

impl Tide {
    pub fn is_low(&self) -> bool { self.height_mm < 500 }
}
