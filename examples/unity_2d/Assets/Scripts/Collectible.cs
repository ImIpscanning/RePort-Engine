using UnityEngine;

// Bobbing gem: gives its points to the player when the player comes within `radius`, then disables itself.
public class Collectible : MonoBehaviour
{
    public PlayerController player;
    public int points = 10;
    public float radius = 0.6f;
    public float bobHeight = 0.25f;

    Vector3 basePos;
    float t;

    void Start()
    {
        basePos = transform.position;
    }

    void Update()
    {
        t += Time.deltaTime;
        transform.position = basePos + Vector3.up * (Mathf.Sin(t * 4f) * bobHeight);
        Vector3 d = player.transform.position - transform.position;
        if (new Vector2(d.x, d.y).magnitude < radius)
        {
            player.AddScore(points);
            gameObject.SetActive(false);
        }
    }
}
