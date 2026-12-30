import SwiftUI
import UIKit

// Full-screen SwiftUI presentations (the launcher) follow the game's orientation policy: every orientation, so the app's list decides, unless Rotation locks it (front_ios.m dm_rotation_vc_mask).
final class DmHostingController<Content: View>: UIHostingController<Content> {
    override var supportedInterfaceOrientations: UIInterfaceOrientationMask { dm_rotation_vc_mask() }

    // The launcher and the in-game settings panel are dark UIs (their views set preferredColorScheme(.dark)). That SwiftUI
    // environment does NOT change how UIKit resolves dynamic colors: a Text with no explicit foreground color draws .primary
    // from UIColor.label, which follows this controller's trait collection. On a phone set to Light appearance label resolves
    // to black, so the panel's titles and row names (which rely on .primary) drew black on the dark card and vanished. Pin the
    // whole presentation to dark so those labels resolve white, regardless of the system appearance.
    override var overrideUserInterfaceStyle: UIUserInterfaceStyle {
        get { .dark }
        set { }   // the panel is always dark; ignore any light override from the presenting hierarchy
    }
}
